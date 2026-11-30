"""Teste de regras automáticas de enquadramento nas bancadas contra a triagem da equipe.

Só contagens, sem nomes (a saída desta análise é pública). A lista de casos, com nomes, vai para o R2 privado
(bancadas/teste_regra.json), para a equipe conferir na triagem se quiser.

Regras comparadas, para cada parlamentar com sinal na bancada (entrada em bancadas/bancadas.json) e para quem só
vota com a pauta (lista "alinhados"):
- A, proposta do James (30/11/2026):
    núcleo = projeto alinhado à pauta (primeiro autor) E comissão temática (titular ou presidente) E frente parlamentar
             E vínculo econômico próprio (empresa do setor ou doações de sócios do setor) E votos com a pauta >= 80%;
    aliado = frente parlamentar E votos com a pauta > 60%;
    o resto fica fora (não há categoria de dúvida).
- B, voto como base e sinais somados:
    sinais fortes: autoria alinhada ou relatoria sobre o tema; comissão; vínculo econômico próprio (empresa, bens);
    vínculo de familiares ou terceiros; doações de sócios do setor; identidade (ocupação ou nome de urna);
    sinal fraco: frente parlamentar.
    núcleo = votos >= 80% e 2 sinais fortes ou mais (partidos de esquerda vão para dúvida);
    aliado = votos >= 60% com algum sinal, ou votos >= 80% sem sinal;
    dúvida = sinal forte com votos abaixo de 60% ou sem votos suficientes;
    o resto fica fora.
- R, regra atual do robô (bancadas.py): categoria e marca de triagem gravadas no enquadramento.
- S, regra atual com a sugestão: nos casos que vão para a triagem, a sugestão do robô (modo de sugestão) no lugar da dúvida.

Referência: decisões da equipe (núcleo, aliado, fora; "incerto" é contado à parte).
Variáveis: BANCADAS (lista separada por vírgula; padrão: todas com decisões). Teste local: ARQ_BANCADAS e ARQ_DECISOES.
"""
import json, os, re, subprocess, sys
from collections import Counter, defaultdict

os.makedirs('saida', exist_ok=True)
LOCAL = os.environ.get('ARQ_BANCADAS')
if LOCAL:
    s3 = None
    bj = json.load(open(LOCAL))
    dec = (json.load(open(os.environ['ARQ_DECISOES'])) or {}).get('decisoes', {}) or {}
else:
    subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
    import boto3
    s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                      aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(),
                      region_name='auto')
    BUCKET = os.environ['R2_BUCKET']

    def ler(k, padrao=None):
        try: return json.loads(s3.get_object(Bucket=BUCKET, Key=k)['Body'].read())
        except Exception as e:
            print('não li', k, type(e).__name__); return padrao
    bj = ler('bancadas/bancadas.json', {}) or {}
    dec = (ler('bancadas/decisoes.json', {}) or {}).get('decisoes', {}) or {}

ESQUERDA = {'PT', 'PSOL', 'PCDOB', 'PSB', 'PDT', 'REDE', 'PV'}
RX_PCT = re.compile(r'em (\d+)% de ([\d.]+) votos')


def sinais(x):
    """Lê as evidências gravadas pelo robô e devolve os sinais usados pelas regras."""
    s = {'autoria': 0, 'relatoria': 0, 'comissao': 0, 'frente': 0, 'emp_propria': 0, 'bens': 0,
         'familiares': 0, 'doacoes': 0, 'identidade': 0, 'voto': None, 'nvotos': 0}
    for e in x.get('ev', []):
        dim, pts, tipo = e[0], e[1], e[2]
        priv = len(e) > 5 and e[5]
        if tipo == 'Votos':
            m = RX_PCT.search(e[3] or '')
            if m: s['voto'], s['nvotos'] = int(m.group(1)) / 100, float(m.group(2))
            continue
        if not pts: continue
        if tipo == 'Projeto alinhado à pauta': s['autoria'] += 1
        elif tipo == 'Relatorias sobre o tema': s['relatoria'] += 1
        elif tipo == 'Comissões': s['comissao'] += 1
        elif tipo == 'Frentes parlamentares': s['frente'] += 1
        elif tipo == 'Doações de campanha de sócios de empresas do setor': s['doacoes'] += 1
        elif tipo in ('Ocupação declarada ao TSE', 'Nome de urna'): s['identidade'] += 1
        elif dim == 'V' and priv: s['familiares'] += 1
        elif dim == 'V' and tipo.startswith('Empresa'): s['emp_propria'] += 1
        elif dim == 'V' and tipo.startswith('Bem'): s['bens'] += 1
    return s


def regra_a(s):
    v = s['voto']
    vinc = s['emp_propria'] or s['doacoes']
    if s['autoria'] and s['comissao'] and s['frente'] and vinc and v is not None and v >= .8: return 'nucleo'
    if s['frente'] and v is not None and v > .6: return 'aliado'
    return 'fora'


def fortes(s):
    return sum(bool(x) for x in (s['autoria'] or s['relatoria'], s['comissao'], s['emp_propria'] or s['bens'],
                                 s['familiares'], s['doacoes'], s['identidade']))


def regra_b(s, partido):
    v, f = s['voto'], fortes(s)
    if v is not None and v >= .8 and f >= 2:
        return 'duvida' if partido in ESQUERDA else 'nucleo'
    if v is not None and v >= .6 and (f or s['frente']): return 'aliado'
    if v is not None and v >= .8: return 'aliado'
    if f: return 'duvida'
    return 'fora'


def regra_s(x):
    if x and x.get('t') and x.get('sug'): return x['sug']
    return regra_r(x)


def regra_r(x):
    if not x: return 'fora'
    if x.get('t'): return 'duvida'
    return x['cat'] if x.get('cat') in ('nucleo', 'aliado') else 'fora'


norm_p = lambda p: re.sub(r'[^A-Z]', '', str(p or '').upper())
ban_com_dec = sorted({kk.split('|', 1)[1] for kk in dec})
alvo = [b.strip() for b in os.environ.get('BANCADAS', '').split(',') if b.strip()] or \
       [b['id'] for b in bj.get('bancadas', [])] or ban_com_dec
P = bj.get('p') or {}
privado, res = {}, {'gerado_enquadramento': bj.get('gerado'), 'bancadas': {}}

for bid in alvo:
    pessoas = {}
    for k, p in P.items():
        x = (p.get('b') or {}).get(bid)
        if x: pessoas[k] = (x, sinais(x), norm_p(p.get('s')), p.get('c') or k[0])
    for a in (bj.get('alinhados') or {}).get(bid, []):
        if a['k'] not in pessoas:
            s = sinais({'ev': []}); s['voto'], s['nvotos'] = a['pct'] / 100, a.get('v') or 0
            pessoas[a['k']] = (None, s, norm_p(a.get('s')), a.get('c') or a['k'][0])

    reg = {'A': Counter(), 'B': Counter(), 'R': Counter(), 'S': Counter()}
    conf = {r: defaultdict(Counter) for r in reg}
    casa = {r: defaultdict(Counter) for r in reg}
    falta_a = Counter(); casos = []
    sem_voto = 0
    for k, (x, s, partido, c) in pessoas.items():
        ra, rb, rr, rs = regra_a(s), regra_b(s, partido), regra_r(x), regra_s(x)
        for r, v in (('A', ra), ('B', rb), ('R', rr), ('S', rs)):
            reg[r][v] += 1; casa[r]['Senado' if k[0] == 'S' else 'Câmara'][v] += 1
        if s['voto'] is None: sem_voto += 1
        d = (dec.get(f'{k}|{bid}') or {}).get('d')
        if d:
            for r, v in (('A', ra), ('B', rb), ('R', rr), ('S', rs)): conf[r][d][v] += 1
            if d == 'nucleo' and ra != 'nucleo':
                for crit, ok in (('projeto alinhado', s['autoria']), ('comissão', s['comissao']), ('frente', s['frente']),
                                 ('empresa ou doação', s['emp_propria'] or s['doacoes']), ('votos >= 80%', s['voto'] is not None and s['voto'] >= .8)):
                    if not ok: falta_a[crit] += 1
        casos.append({'k': k, 'equipe': d, 'A': ra, 'B': rb, 'R': rr, 'S': rs, 'voto': s['voto'], 'sinais': {kk: vv for kk, vv in s.items() if vv and kk not in ('voto',)}})

    def medir(r):
        cf = conf[r]; tot = sum(sum(c.values()) for c in cf.values())
        decid = sum(n for d, c in cf.items() if d != 'incerto' for v, n in c.items() if v != 'duvida')
        certo_ = sum(n for d, c in cf.items() if d != 'incerto' for v, n in c.items() if v == d)
        membros_eq = sum(n for d in ('nucleo', 'aliado') for n in cf[d].values())
        membros_ok = sum(cf[d][v] for d in ('nucleo', 'aliado') for v in ('nucleo', 'aliado'))
        return {'casos_com_decisao': tot, 'decididos_pela_regra_sem_duvida': decid,
                'acerto_exato_entre_decididos': round(certo_ / decid, 3) if decid else None,
                'membros_da_equipe_reconhecidos_como_membros': f'{membros_ok} de {membros_eq}',
                'matriz_equipe_x_regra': {d: dict(c) for d, c in cf.items()}}

    res['bancadas'][bid] = {
        'universo': len(pessoas), 'sem_votos_suficientes': sem_voto,
        'decisoes_da_equipe': dict(Counter((dec.get(f'{k}|{bid}') or {}).get('d') or 'sem decisão' for k in pessoas)),
        'resultado_por_regra': {r: dict(c) for r, c in reg.items()},
        'por_casa': {r: {cc: dict(n) for cc, n in casa[r].items()} for r in reg},
        'comparacao_com_a_equipe': {r: medir(r) for r in reg},
        'nucleo_da_equipe_que_a_regra_A_perde_por_criterio': dict(falta_a.most_common()),
    }
    privado[bid] = casos

txt = json.dumps(res, ensure_ascii=False, indent=1)
print(txt)
open('saida/resultado.json', 'w').write(txt + '\n')
if s3:
    s3.put_object(Bucket=BUCKET, Key='bancadas/teste_regra.json', Body=json.dumps(privado, ensure_ascii=False).encode(), ContentType='application/json')
    print('casos com nomes gravados no R2: bancadas/teste_regra.json')
else:
    json.dump(privado, open('/tmp/teste_regra_privado.json', 'w'), ensure_ascii=False)
