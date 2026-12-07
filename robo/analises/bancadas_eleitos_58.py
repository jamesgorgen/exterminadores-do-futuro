"""Bancadas temáticas na 58ª legislatura: enquadramento prévio dos eleitos de 2026, para a triagem de janeiro.

Decisão do James (2/12/2026): os reeleitos herdam o enquadramento; os novatos passam pela regra automática e a equipe
confere os casos em dúvida. Nada vai para o site antes de 1/2/2027.

- Reeleitos (e quem troca de Casa ou volta): herdam a decisão da equipe em bancadas/decisoes.json e, sem decisão, o
  resultado da regra em bancadas/bancadas.json (só o que não estava pendente de triagem).
- Novatos: só há sinais de vínculo, porque ainda não têm projetos, votos, relatorias, comissões nem frentes. A análise
  procura, pelo nome e pelo CPF parcial do quadro de sócios da Receita, as empresas do eleito; lê bens declarados ao TSE
  em 2026, ocupação e nome de urna, e doações de 2026 de sócios de empresas do setor. Depois aplica as mesmas regras de
  robo/bancadas.py (enquadrar e enquadramento automático, com atuação zero). Familiares e terceiros ficam para depois
  (bancadas_familiares.py roda sobre os parlamentares em exercício).

Entrada privada: R2 legislatura/eleitos_2026.json (de eleitos_2026.py), bancadas/*.json, receita/cnpj/, tse/.
Saída privada (R2): legislatura/bancadas_58.json, lida pela triagem. Saída pública (saida/): só contagens.
Roda pela fila das análises avulsas."""
import csv, io, json, os, re, subprocess, sys, time, unicodedata, zipfile, collections
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3

T0 = time.time()
def log(*a): print(f'[{(time.time()-T0)/60:.1f} min]', *a, flush=True)
def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9 ]', ' ', s)).strip()
def dig(s): return re.sub(r'\D', '', str(s or ''))
csv.field_size_limit(10**9)
OUT = 'saida'; os.makedirs(OUT, exist_ok=True); os.makedirs('/tmp/r2', exist_ok=True)
B = os.environ.get('R2_BUCKET', 'exterminadores-dados')
S3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(), region_name='auto')
def r2json(chave, padrao=None):
    try: return json.loads(S3.get_object(Bucket=B, Key=chave)['Body'].read())
    except Exception as e: log('sem', chave, e); return padrao
IDX = r2json('receita/cnpj/indice.json')
MES = IDX['mes_atual']; NO_R2 = {a[0] for a in IDX['arquivos'] if a[1]}
def baixar(chave):
    destino = '/tmp/r2/' + chave.replace('/', '_')
    if chave not in NO_R2 and not chave.startswith('tse/'): return None
    if not os.path.exists(destino):
        try: S3.download_file(B, chave, destino)
        except Exception as e: log('sem', chave, e); return None
    return destino
def ler_receita(nome, tratar):
    z = baixar(f'receita/cnpj/{MES}/{nome}')
    if not z: log('não baixou', nome); return
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            with zf.open(n) as f:
                for r in csv.reader(io.TextIOWrapper(f, encoding='latin-1', errors='ignore'), delimiter=';'): tratar(r)
    os.remove(z)

# ---------------------------------------------------------------- regras (as mesmas de robo/bancadas.py)
REG = json.load(open('bancadas-regras.json'))
PES, LIM, BAN = REG['pesos'], REG['limites'], REG['bancadas']
BID = {b['id']: b for b in BAN}
for b in BAN:
    for campo in ('bens', 'ocupacao', 'urna'): b['_' + campo] = [re.compile(x) for x in b.get(campo, [])]
def casa(rx, t): return next((r.pattern for r in rx if r.search(t)), None)
def dono_cnae(cn):
    melhor, tam = None, -1
    for b in BAN:
        for pfx in b.get('cnae') or []:
            if cn.startswith(pfx) and len(pfx) > tam: melhor, tam = b['id'], len(pfx)
    return melhor
def setores(cnaes): return {bid for b in BAN for bid in [b['id']] for c in cnaes if c and any(c.startswith(p) for p in b.get('cnae') or [])}
POLITICA = re.compile(r'SENADOR|DEPUTADO|VEREADOR|PREFEITO|GOVERNADOR|MINISTRO DE ESTADO|SECRETARIO|SERVIDOR PUBLICO|OUTROS|APOSENTADO|EMPRESARIO|ADVOGADO|ADMINISTRADOR')
XP_PART = {norm(x) for x in (REG.get('excluir_sempre') or {}).get('partidos', [])}
AUTO = REG.get('automatico') or {}
AUTO_ESQ = {norm(x) for x in AUTO.get('excluir_partidos', [])}

def enquadrar(s, lim):
    V, A, E, C = s['V'], s['A'], s['E'], s['contra']
    if V < lim['vinculo_minimo'] and E < lim['especifica_minima']: return None, None
    if V < lim['vinculo'] and C >= E: return None, None
    if V >= lim['vinculo'] and A >= lim['atuacao_nucleo']: cat = 'nucleo'
    elif V < lim['vinculo'] and E >= lim['especifica_aliado'] and A >= lim['atuacao_aliado']: cat = 'aliado'
    elif V >= lim['vinculo']: cat = 'interesse'
    else: cat = 'duvida'
    claro = (cat == 'nucleo' and E >= 1) or (cat == 'aliado' and E >= lim['especifica_aliado_automatico'])
    return cat, (not claro or C >= 2)
def sinais_auto(s):
    x = collections.Counter()
    for dim, pts, tipo, *resto in s['ev']:
        if not pts: continue
        if tipo in ('Ocupação declarada ao TSE', 'Nome de urna'): x['identidade'] += 1
        elif tipo == 'Doações de campanha de sócios de empresas do setor': x['doacoes'] += 1
        elif dim == 'V' and tipo.startswith('Empresa'): x['empresa'] += 1
    return x
def automatico(partido, s, na):
    if not na or norm(partido) in AUTO_ESQ: return None
    x = sinais_auto(s); V = s['V']
    porque = [{'empresa': 'empresa no setor', 'identidade': 'ocupação ou nome de urna'}.get(t, t) for t in na.get('sinais', []) if x[t]]
    if na.get('vinculo_minimo') and V >= na['vinculo_minimo']: porque.append(f'vínculo somado {V:g}')
    if porque: return 'nucleo', 'núcleo por ' + ', '.join(porque)
    return 'aliado', 'aliado: sinais na bancada sem o vínculo que define o núcleo'

# ---------------------------------------------------------------- eleitos e herança
EL = r2json('legislatura/eleitos_2026.json', [])
TIT = [e for e in EL if e['cargo'] in ('deputado', 'senador')]
BC = r2json('bancadas/decisoes.json', {}) or {}
DEC = BC.get('decisoes') or {}
BJ = (r2json('bancadas/bancadas.json', {}) or {}).get('p', {})
log('eleitos titulares', len(TIT), '| decisões da equipe', len(DEC), '| parlamentares na triagem atual', len(BJ))

saida, cont = {}, collections.Counter()
def chave58(e): return (e['base'][0] if e['categoria'] == 'reeleito' and e['base'] else 'E' + str(e.get('sq') or e['cpf']))
NOVOS = []
for e in TIT:
    k = chave58(e)
    reg = {'n': e.get('urna') or e.get('nome'), 'nome': e.get('nome'), 's': e.get('partido'), 'uf': e['uf'], 'c': 'S' if e['cargo'] == 'senador' else 'C',
           'cat58': e['categoria'], 'base': e['base'], 'b': {}}
    saida[k] = reg
    xp = norm(e.get('partido')) in XP_PART
    if e['categoria'] in ('reeleito', 'troca_de_casa', 'volta'):
        for kb in e['base']:
            for bid in BID:
                d = DEC.get(f'{kb}|{bid}')
                x = (BJ.get(kb) or {}).get('b', {}).get(bid)
                # Mesmo formato dos cartões da triagem (cat, t, V, A, E, C, ev), com a origem da herança.
                base = {kk: (x or {}).get(kk, 0) for kk in ('V', 'A', 'E', 'C')} | {'ev': list((x or {}).get('ev') or [])}
                if xp and ((d or {}).get('d') in ('nucleo', 'aliado') or (x and x['cat'] in ('nucleo', 'aliado'))):
                    reg['b'][bid] = base | {'cat': 'fora', 't': 0, 'por': 'partido', 'xp': 1}; continue
                if d and d.get('d'):
                    reg['b'][bid] = base | {'cat': d['d'] if d['d'] in ('nucleo', 'aliado', 'fora') else (x or {}).get('cat', 'duvida'), 't': 0 if d['d'] in ('nucleo', 'aliado', 'fora') else 1,
                                           'por': 'equipe', 'herdado': kb, 'dh': d['d']}
                elif x and not x.get('t') and x['cat'] in ('nucleo', 'aliado'):
                    reg['b'][bid] = base | {'cat': x['cat'], 't': 0, 'por': 'regra', 'herdado': kb}
                elif x and x.get('t'):
                    reg['b'][bid] = base | {'cat': x['cat'], 't': 1, 'por': 'triagem', 'herdado': kb}
                else: continue
                reg['b'][bid]['ev'] = reg['b'][bid]['ev'] + [['A', 0, 'Herança da 57ª', f"{'Decisão da equipe' if d and d.get('d') else 'Regra'} sobre o mandato anterior ({kb})", '']]
        for bid, x in reg['b'].items(): cont[(e['categoria'], bid, x['por'], x['cat'])] += 1
        # Quem volta ou troca de Casa sem registro na triagem atual passa também pela busca de vínculos dos novatos.
        if e['categoria'] != 'reeleito' and not reg['b']: NOVOS.append((k, e))
    else:
        NOVOS.append((k, e))
log('para a busca de vínculos (novatos e sem registro):', len(NOVOS))

# ---------------------------------------------------------------- empresas dos novatos (quadro de sócios da Receita)
ALVO_SOC = {}
for k, e in NOVOS:
    cpf = dig(e.get('cpf'))
    if len(cpf) == 11: ALVO_SOC[(norm(e.get('nome')), cpf[3:9])] = k
# doações de 2026 (pessoas físicas) aos novatos
DOA = collections.defaultdict(lambda: collections.defaultdict(float)); TOT = collections.defaultdict(float); DNOME = {}
CPF_K = {dig(e.get('cpf')): k for k, e in NOVOS}
z = baixar('tse/prestacao_de_contas_eleitorais_candidatos_2026.zip')
if z:
    with zipfile.ZipFile(z) as zf:
        log('prestação de contas 2026:', [n for n in zf.namelist() if 'BRASIL' in n][:8])
        for n in zf.namelist():
            if not (n.startswith('receitas_candidatos') and 'BRASIL' in n and 'originario' not in n and n.endswith('.csv')): continue
            with zf.open(n) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1', errors='ignore'), delimiter=';'):
                    k = CPF_K.get(dig(r.get('NR_CPF_CANDIDATO')))
                    if not k: continue
                    doc = dig(r.get('NR_CPF_CNPJ_DOADOR'))
                    if len(doc) != 11 or doc in CPF_K: continue
                    try: v = float((r.get('VR_RECEITA') or '0').replace('.', '').replace(',', '.'))
                    except ValueError: continue
                    ch = (norm(r.get('NM_DOADOR') or r.get('NM_DOADOR_RFB')), doc[3:9])
                    DOA[ch][k] += v; TOT[k] += v; DNOME[ch] = (r.get('NM_DOADOR') or '').strip().title()
    os.remove(z)
log('doadores pessoas físicas dos novatos', len(DOA))

EMP = collections.defaultdict(dict)     # novato -> cnpj básico -> qualificação
DOADOR_EMP = collections.defaultdict(set)
def t_soc(r):
    if len(r) < 6 or r[1] != '2': return
    ch = (norm(r[2]), r[3].strip('*'))
    k = ALVO_SOC.get(ch)
    if k: EMP[k][r[0]] = r[4]
    if ch in DOA: DOADOR_EMP[ch].add(r[0])
for i in range(10): ler_receita(f'Socios{i}.zip', t_soc)
log('novatos com empresas', len(EMP), '| empresas', sum(len(v) for v in EMP.values()), '| doadores sócios', len(DOADOR_EMP))

# bens declarados em 2026
BENS = collections.defaultdict(list); SQ_K = {str(e.get('sq')): k for k, e in NOVOS}
z = baixar('tse/bem_candidato_2026.zip')
if z:
    with zipfile.ZipFile(z) as zf:
        for n in zf.namelist():
            if not n.endswith('.csv') or ('BRASIL' not in n.upper() and any('BRASIL' in x.upper() for x in zf.namelist())): continue
            with zf.open(n) as f:
                for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1', errors='ignore'), delimiter=';'):
                    k = SQ_K.get(r.get('SQ_CANDIDATO'))
                    if k: BENS[k].append({'tipo': r.get('DS_TIPO_BEM_CANDIDATO'), 'desc': r.get('DS_BEM_CANDIDATO'), 'valor': r.get('VR_BEM_CANDIDATO')})
    os.remove(z)
BENS_CNPJ = collections.defaultdict(set)
for k, l in BENS.items():
    for x in l:
        for m in re.findall(r'\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}', x.get('desc') or ''):
            if len(dig(m)) == 14: BENS_CNPJ[dig(m)[:8]].add(k)
log('novatos com bens', len(BENS), '| CNPJs nos bens', len(BENS_CNPJ))

ALVO = {c for v in EMP.values() for c in v} | set(BENS_CNPJ) | {c for s in DOADOR_EMP.values() for c in s}
ATV, RAZAO = {}, {}
def t_est(r):
    if len(r) < 21 or r[0] not in ALVO: return
    a = ATV.setdefault(r[0], {'p': set(), 's': set(), 'ativa': False})
    a['p'].add(r[11]); a['s'] |= {x for x in r[12].split(',') if x}; a['ativa'] = a['ativa'] or r[5] == '02'
for i in range(10): ler_receita(f'Estabelecimentos{i}.zip', t_est)
def t_emp(r):
    if len(r) >= 2 and r[0] in ALVO: RAZAO[r[0]] = r[1].strip()
for i in range(10): ler_receita(f'Empresas{i}.zip', t_emp)
log('empresas com atividade lida', len(ATV))

# ---------------------------------------------------------------- sinais e enquadramento dos novatos
fmtv = lambda v: f"R$ {v:,.0f}".replace(',', '.')
url = lambda c: f"https://casadosdados.com.br/solucao/cnpj?q={c}"
for k, e in NOVOS:
    S = {b['id']: {'V': 0, 'A': 0, 'E': 0, 'contra': 0, 'ev': []} for b in BAN}
    def ev(bid, pts, tipo, txt, u='', priv=0):
        S[bid]['V'] += pts; S[bid]['ev'].append(['V', pts, tipo, txt, u] + ([1] if priv else []))
    pts = collections.Counter()
    for c, q in EMP.get(k, {}).items():
        a = ATV.get(c)
        if not a or not a['ativa']: continue
        dono = next((dono_cnae(cn) for cn in sorted(a['p']) if dono_cnae(cn)), None)
        if dono and pts[dono] < PES['empresa_max']:
            ev(dono, PES['empresa'], 'Empresa', f"{RAZAO.get(c, c)} (atividade principal {sorted(a['p'])[0]})", url(c)); pts[dono] += PES['empresa']
        for bid in setores(a['s']) - setores(a['p']):
            ev(bid, PES['empresa_secundaria'], 'Empresa (atividade secundária)', RAZAO.get(c, c), url(c))
    for b in BAN:
        bid, pb = b['id'], 0
        for x in BENS.get(k, []):
            t = norm(f"{x['tipo']} {x['desc']}")
            if casa(b['_bens'], t) and pb < PES['bem_max']:
                ev(bid, PES['bem'], 'Bem declarado ao TSE (2026)', f"{x['tipo']}: {(x['desc'] or '').strip()[:140]} (R$ {x['valor']})"); pb += PES['bem']
        o = norm(e.get('ocupacao'))
        if o and not POLITICA.search(o) and casa(b['_ocupacao'], o): ev(bid, PES['ocupacao'], 'Ocupação declarada ao TSE', o.capitalize())
        u = norm(e.get('urna'))
        if u and casa(b['_urna'], u): ev(bid, PES['urna'], 'Nome de urna', u.title())
    for c, ks in BENS_CNPJ.items():
        a = ATV.get(c)
        if k in ks and a:
            for bid in setores(a['p'] | a['s']):
                ev(bid, PES['bem_cnpj'] if a['ativa'] else 1, 'Empresa citada nos bens declarados ao TSE', RAZAO.get(c, c) + ('' if a['ativa'] else ' (inativa)'), url(c))
    doa = collections.defaultdict(lambda: [0.0, {}])
    for ch, emps in DOADOR_EMP.items():
        if k not in DOA[ch]: continue
        for bid in {bid for c in emps if (ATV.get(c) or {}).get('ativa') for bid in setores(ATV[c]['p'])}:
            d = doa[bid]; d[0] += DOA[ch][k]; d[1][DNOME.get(ch, '')] = DOA[ch][k]
    for bid, (v, ds) in doa.items():
        sh = v / TOT[k] if TOT[k] else 0
        if v < PES['doacao_minima'] or not (v >= PES['doacao_media_valor'] or sh >= PES['doacao_media_parcela']): continue
        p_ = PES['doacao_alta'] if (v >= PES['doacao_alta_valor'] or sh >= PES['doacao_alta_parcela']) else PES['doacao_media']
        top = '; '.join(f"{n} ({fmtv(x)})" for n, x in sorted(ds.items(), key=lambda i: -i[1])[:3])
        ev(bid, p_, 'Doações de campanha de sócios de empresas do setor', f"{fmtv(v)} em 2026, {round(100 * sh)}% das doações de pessoas físicas. Maiores: {top}"[:400], '', 1)
    reg = saida[k]['b']
    xp = norm(e.get('partido')) in XP_PART
    for bid, s in S.items():
        cat, triar = enquadrar(s, {**LIM, **(BID[bid].get('limites') or {})})
        if not cat: continue
        if xp: reg[bid] = {'cat': 'fora', 't': 0, 'por': 'partido', 'xp': 1, 'V': s['V'], 'A': 0, 'E': 0, 'C': 0, 'ev': s['ev']}; cont[('novato', bid, 'partido', 'fora')] += 1; continue
        r = {'cat': cat, 'por': 'regra', 't': 1 if triar else 0, 'V': s['V'], 'A': 0, 'E': 0, 'C': 0, 'ev': s['ev']}
        if triar:
            na = BID[bid].get('nucleo_automatico')
            au = automatico(e.get('partido'), s, na) if na else None
            if au: r.update(cat=au[0], t=0, motivo=au[1])
            elif not BID[bid].get('sem_sugestao'):
                sug = automatico(e.get('partido'), s, BID[bid].get('nucleo_sugerido') or AUTO.get('sugestao_padrao'))
                if sug: r.update(sug=sug[0], sm=sug[1])
        reg[bid] = r
        cont[('novato', bid, 'triagem' if r['t'] else 'regra', r['cat'])] += 1

out = {'gerado': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'mes_receita': MES, 'versao_regras': REG.get('versao'),
       'nota': 'Prévia da 58ª legislatura para a triagem de janeiro; não publicar antes de 1/2/2027.',
       'bancadas': [{kk: b[kk] for kk in ('id', 'nome', 'descricao')} | {'pautas': b.get('pautas', [])} for b in BAN],
       'fontes': {'frentes': True}, 'votacoes': {}, 'sugestoes': {}, 'proposicoes_chave': {}, 'alinhados': {}, 'excluidos_partido': [], 'p': saida}
S3.put_object(Bucket=B, Key='legislatura/bancadas_58.json', Body=json.dumps(out, ensure_ascii=False, separators=(',', ':')).encode(), ContentType='application/json')
resumo = {'gerado': out['gerado'], 'eleitos': len(saida), 'por_categoria': collections.Counter(x['cat58'] for x in saida.values()),
          'com_alguma_bancada': sum(1 for x in saida.values() if any(b['cat'] in ('nucleo', 'aliado') for b in x['b'].values())),
          'triagem_novatos': sum(1 for x in saida.values() for b in x['b'].values() if b.get('t') and b.get('por') == 'regra'),
          'contagem': {'|'.join(k): n for k, n in sorted(cont.items())}}
json.dump(resumo, open(f'{OUT}/resumo.json', 'w'), ensure_ascii=False, indent=1)
log('gravado no R2: legislatura/bancadas_58.json')
log(json.dumps(resumo, ensure_ascii=False, indent=1))
