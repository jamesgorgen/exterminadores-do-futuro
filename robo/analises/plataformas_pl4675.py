"""Bancada das plataformas digitais nas votações do PL 4675/2025 na Câmara (03/12/2026), só com contagens.

A saída desta análise é pública: nenhum nome, nenhum id. Os membros vêm do R2 privado, pela mesma regra de
bancada_card.py (decisão da equipe "nucleo" ou "aliado"; sem decisão, o enquadramento da regra fora da triagem;
PT e PSOL excluídos). Os votos vêm direto da API da Câmara, porque o robô do site só grava a votação no dia seguinte.
Votações: urgência (18/03/2026), adiamento da votação e subemenda substitutiva (texto-base) de 03/12/2026.
"""
import json, os, subprocess, sys, urllib.request
from collections import Counter, defaultdict
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3

BAN = 'plataformas'
VOTS = {'urgencia': '2579791-17', 'adiamento': '2562481-42', 'texto_base': '2562481-46'}
os.makedirs('saida', exist_ok=True)
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(),
                  region_name='auto')
BUCKET = os.environ['R2_BUCKET']


def ler(k, padrao=None):
    try: return json.loads(s3.get_object(Bucket=BUCKET, Key=k)['Body'].read())
    except Exception as e:
        print('não li', k, type(e).__name__); return padrao


def votos(vid):
    req = urllib.request.Request(f'https://dadosabertos.camara.leg.br/api/v2/votacoes/{vid}/votos', headers={'Accept': 'application/json'})
    for _ in range(4):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return {'C' + str(v['deputado_']['id']): v['tipoVoto'] for v in json.load(r)['dados']}
        except Exception as e:
            print('falha', vid, type(e).__name__)
    return None


bj = ler('bancadas/bancadas.json', {})
dec = (ler('bancadas/decisoes.json', {}) or {}).get('decisoes', {}) or {}
XP = set(bj.get('excluidos_partido') or [])
dec = {kk: d for kk, d in dec.items() if kk.split('|')[0] not in XP}
indice = json.load(open('dados/indice.json'))['p']

membros = {}
for kk, d in dec.items():
    k, b = kk.split('|', 1)
    if b == BAN and d.get('d') in ('nucleo', 'aliado') and not (((bj.get('p') or {}).get(k) or {}).get('b') or {}).get(BAN):
        membros[k] = d['d']
for k, p in (bj.get('p') or {}).items():
    x = (p.get('b') or {}).get(BAN)
    if not x: continue
    d = dec.get(f'{k}|{BAN}')
    if d:
        if d.get('d') in ('nucleo', 'aliado'): membros[k] = d['d']
    elif not x.get('t') and x.get('cat') in ('nucleo', 'aliado'):
        membros[k] = x['cat']

dep = {k: c for k, c in membros.items() if k[0] == 'C'}
V = {nome: votos(vid) for nome, vid in VOTS.items()}
res = {'bancada': BAN, 'gerado_bancadas': bj.get('gerado'), 'membros_total': len(membros),
       'deputados': len(dep), 'deputados_em_exercicio': sum(1 for k in dep if (indice.get(k) or {}).get('ex')),
       'por_categoria': dict(Counter(dep.values())), 'votacoes': VOTS, 'falhas_api': [n for n, v in V.items() if v is None]}
for nome, vv in V.items():
    if vv is None: continue
    cat, grp = defaultdict(Counter), defaultdict(Counter)
    for k, c in dep.items():
        voto = vv.get(k, 'ausente')
        cat[c][voto] += 1; cat['total'][voto] += 1
        grp[(indice.get(k) or {}).get('cl') or 'sem grupo'][voto] += 1
    res[nome] = {'por_categoria': {c: dict(n) for c, n in cat.items()}, 'por_grupo': {g: dict(n) for g, n in grp.items()}}
if V.get('urgencia') and V.get('texto_base'):
    res['urgencia_para_texto_base'] = dict(Counter(f"{V['urgencia'].get(k, 'ausente')} > {V['texto_base'].get(k, 'ausente')}" for k in dep))
al = [x for x in ((bj.get('alinhados') or {}).get(BAN) or []) if x.get('k', '')[:1] == 'C']
if V.get('texto_base'):
    res['alinhados_sem_pertencer_texto_base'] = {'total': len(al), 'voto': dict(Counter(V['texto_base'].get(x['k'], 'ausente') for x in al))}
txt = json.dumps(res, ensure_ascii=False, indent=1)
print(txt)
open('saida/resultado.json', 'w').write(txt + '\n')
