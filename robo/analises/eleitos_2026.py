"""Eleitos em 2026 para a Câmara e o Senado (58ª legislatura), cruzados com a base da plataforma.

Lê a consulta de candidatos do TSE de 2026 no R2 (tse/consulta_cand_2026.zip) e separa:
- deputados federais eleitos (por QP ou por média);
- senadores eleitos e os suplentes deles (1º e 2º);
e liga cada um a um parlamentar da base, primeiro pelo CPF (cadastro TSE do PLP 299) e, na falta, pelo nome e pela UF.

Categorias: reeleito (mesma Casa), troca de Casa (deputado que vai ao Senado ou o contrário), volta (já esteve na base,
fora do mandato agora) e novato (não está na base).

Saída pública (pasta saida/, ramo analises-saida-eleitos_2026): eleitos-2026.json, só com dados públicos do TSE
(nome de urna, nome civil, partido, UF, cargo) e a categoria, sem CPF; resumo.json com as contagens.
Saída privada (R2): legislatura/eleitos_2026.json, com o CPF, para o enquadramento automático dos novatos nas bancadas.
Roda pela fila das análises avulsas."""
import csv, io, json, os, re, subprocess, sys, time, unicodedata, zipfile, collections
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3

T0 = time.time()
def log(*a): print(f'[{(time.time()-T0)/60:.1f} min]', *a, flush=True)
def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z ]', ' ', s)).strip()
def dig(s): return re.sub(r'\D', '', str(s or ''))
csv.field_size_limit(10**9)
OUT = 'saida'; os.makedirs(OUT, exist_ok=True); os.makedirs('/tmp/r2', exist_ok=True)
B = os.environ.get('R2_BUCKET', 'exterminadores-dados')
S3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(), region_name='auto')

# ---------------------------------------------------------------- base da plataforma
IND = json.load(open('dados/indice.json'))['p']
subprocess.run('git fetch -q --depth 1 origin analises-saida-plp299_tudo', shell=True)
def doramo(n): return json.loads(subprocess.run(f'git show FETCH_HEAD:{n}', shell=True, capture_output=True).stdout or b'null')
CPF = {}
for arq, chave, pre in (('senadores_tse.json', 'senadores', 'S'), ('deputados_tse.json', 'deputados', 'C')):
    for c, s in (doramo(arq) or {}).get(chave, {}).items():
        for t in s.get('tse', []) + [s]:
            d = dig(t.get('cpf'))
            if len(d) == 11: CPF.setdefault(d, set()).add(pre + c)
POR_NOME = collections.defaultdict(set)
for k, p in IND.items(): POR_NOME[(norm(p.get('n')), p.get('uf'))].add(k)
log('base', len(IND), 'parlamentares;', len(CPF), 'CPFs conhecidos')

# ---------------------------------------------------------------- TSE 2026
def eleito(r): return (r.get('DS_SIT_TOT_TURNO') or '').upper().startswith('ELEITO')
z = '/tmp/r2/consulta_cand_2026.zip'
S3.download_file(B, 'tse/consulta_cand_2026.zip', z)
CARGOS = {'DEPUTADO FEDERAL': 'deputado', 'SENADOR': 'senador', '1º SUPLENTE': 'suplente1', '2º SUPLENTE': 'suplente2',
          '1O SUPLENTE': 'suplente1', '2O SUPLENTE': 'suplente2'}
with zipfile.ZipFile(z) as zf:
    nomes = [n for n in zf.namelist() if n.lower().endswith('.csv')]
    log('arquivos no zip', nomes)
    # Lê o nacional e os das UFs: em 2/12 o resultado do Amapá faltava num deles. Fica uma linha por candidatura,
    # a que tiver situação definida (eleito, suplente, não eleito) em vez de vazia ou #NULO.
    melhor = {}
    for n in nomes:
        with zf.open(n) as f:
            for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1', errors='ignore'), delimiter=';'):
                cargo = CARGOS.get((r.get('DS_CARGO') or '').strip().upper())
                if not cargo: continue
                k = (r.get('SQ_CANDIDATO'), r.get('NR_TURNO'))
                definida = (r.get('DS_SIT_TOT_TURNO') or '#NULO') not in ('#NULO', '', '#NE')
                if k not in melhor or (definida and not melhor[k][2]): melhor[k] = (cargo, r, definida)
    linhas = [(c, r) for c, r, _ in melhor.values()]

# UF sem resultado nenhum na cópia do R2 (em dezembro, o Amapá veio todo #NULO): completa pela votação por município e
# zona do TSE, baixada direto do CDN, que traz a situação de cada candidato no turno.
TSE = 'https://cdn.tse.jus.br/estatistica/sead/odsele'
sem_res = sorted({r['SG_UF'] for c, r in linhas if c in ('deputado', 'senador')} - {r['SG_UF'] for c, r in linhas if c in ('deputado', 'senador') and eleito(r)})
if sem_res:
    log('UFs sem resultado na consulta de candidatos:', sem_res, '— lendo a votação por zona do TSE')
    import requests
    z2 = '/tmp/r2/votacao_munzona_2026.zip'
    try:
        with requests.get(f'{TSE}/votacao_candidato_munzona/votacao_candidato_munzona_2026.zip', stream=True, timeout=900,
                          headers={'User-Agent': 'Mozilla/5.0 (observatorio)'}) as rq:
            rq.raise_for_status()
            with open(z2, 'wb') as f:
                for b in rq.iter_content(1 << 20): f.write(b)
        sit = {}
        with zipfile.ZipFile(z2) as zf:
            for n in zf.namelist():
                if not n.endswith('.csv') or not any(f'_{u}.' in n.upper() for u in sem_res): continue
                with zf.open(n) as f:
                    for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1', errors='ignore'), delimiter=';'):
                        st = (r.get('DS_SIT_TOT_TURNO') or '').strip()
                        if st and st not in ('#NULO', '#NE'): sit[r.get('SQ_CANDIDATO')] = st
        n_ok = 0
        for c, r in linhas:
            if r['SG_UF'] in sem_res and r.get('SQ_CANDIDATO') in sit:
                r['DS_SIT_TOT_TURNO'] = sit[r['SQ_CANDIDATO']]; n_ok += 1
        log('situações completadas pela votação por zona:', n_ok)
    except Exception as e:
        log('não foi possível ler a votação por zona do TSE:', e)
    ap = collections.Counter((r.get('DS_SIT_TOT_TURNO'), r.get('DS_SITUACAO_CANDIDATURA')) for c, r in linhas if c == 'deputado' and r['SG_UF'] == 'AP')
    log('Amapá, deputado federal (situação no turno, situação da candidatura):', dict(ap))
log('candidaturas a deputado federal, senador e suplentes', len(linhas))

# Suplentes de senador: entram os da chapa do senador eleito (mesmo número e UF).
chapas = {(r['SG_UF'], r.get('NR_CANDIDATO')) for c, r in linhas if c == 'senador' and eleito(r)}
eleitos, vistos = [], set()
for cargo, r in linhas:
    if cargo in ('deputado', 'senador') and not eleito(r): continue
    if cargo.startswith('suplente') and (r['SG_UF'], r.get('NR_CANDIDATO')) not in chapas: continue
    chave = (cargo, r['SG_UF'], dig(r.get('NR_CPF_CANDIDATO')) or norm(r.get('NM_CANDIDATO')))
    if chave in vistos: continue          # o arquivo pode repetir a linha do 2º turno ou de candidatura renovada
    vistos.add(chave)
    eleitos.append((cargo, r))

def ligar(r):
    k = CPF.get(dig(r.get('NR_CPF_CANDIDATO')))
    if k: return sorted(k), 'cpf'
    for nome in (r.get('NM_URNA_CANDIDATO'), r.get('NM_SOCIAL_CANDIDATO'), r.get('NM_CANDIDATO')):
        k = POR_NOME.get((norm(nome), r['SG_UF']))
        if k: return sorted(k), 'nome'
    return [], None

pub, priv, cont = [], [], collections.Counter()
for cargo, r in eleitos:
    codigos, como = ligar(r)
    casa = 'S' if cargo != 'deputado' else 'C'
    noBase = [c for c in codigos if c in IND]
    if not noBase: cat = 'novato'
    elif any(c[0] == casa and IND[c].get('ex') for c in noBase): cat = 'reeleito'
    elif any(IND[c].get('ex') for c in noBase): cat = 'troca_de_casa'
    else: cat = 'volta'
    if cargo.startswith('suplente'): cat = 'suplente_' + cat
    cont[(cargo, cat)] += 1
    if como == 'nome': cont[('ligados_por_nome', cargo)] += 1
    item = {'cargo': cargo, 'uf': r['SG_UF'], 'urna': r.get('NM_URNA_CANDIDATO'), 'nome': r.get('NM_CANDIDATO'),
            'partido': r.get('SG_PARTIDO'), 'federacao': r.get('NM_FEDERACAO') or None, 'numero': r.get('NR_CANDIDATO'),
            'situacao': r.get('DS_SIT_TOT_TURNO'), 'categoria': cat, 'base': noBase, 'ligacao': como, 'sq': r.get('SQ_CANDIDATO')}
    pub.append(item)
    priv.append({**item, 'cpf': dig(r.get('NR_CPF_CANDIDATO')), 'nascimento': r.get('DT_NASCIMENTO'),
                 'ocupacao': r.get('DS_OCUPACAO')})

pub.sort(key=lambda x: (x['cargo'], x['uf'], norm(x['urna'])))
resumo = {'gerado': time.strftime('%Y-%m-%d %H:%M'), 'linhas_tse': len(linhas),
          'eleitos': collections.Counter(x['cargo'] for x in pub),
          'por_categoria': {f'{a}|{b}': n for (a, b), n in sorted(cont.items())},
          'situacoes_tse': collections.Counter((r.get('DS_SIT_TOT_TURNO') or '?') for c, r in linhas if c in ('deputado', 'senador'))}
json.dump(pub, open(f'{OUT}/eleitos-2026.json', 'w'), ensure_ascii=False, indent=1)
json.dump(resumo, open(f'{OUT}/resumo.json', 'w'), ensure_ascii=False, indent=1)
S3.put_object(Bucket=B, Key='legislatura/eleitos_2026.json', Body=json.dumps(priv, ensure_ascii=False).encode(),
              ContentType='application/json')
log(json.dumps(resumo, ensure_ascii=False, indent=1))
# Conferência rápida: a Câmara tem 513 cadeiras e o Senado renova 54 em 2026.
if resumo['eleitos'].get('deputado') != 513: log('ATENÇÃO: deputados eleitos ≠ 513 (totalização incompleta ou recontagem?)')
if resumo['eleitos'].get('senador') != 54: log('ATENÇÃO: senadores eleitos ≠ 54')
