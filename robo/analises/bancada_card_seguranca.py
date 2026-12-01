"""Totais da bancada de segurança para os cards da PEC 32/2015 (maioridade penal), sem nomes (a saída é pública).

Mesma regra de quem conta de bancada_card.py: decisão da equipe "nucleo" ou "aliado"; sem decisão, o enquadramento
da regra, só nos casos que não foram para a triagem. Cruza os membros e os alinhados com várias votações de referência
e com partido, grupo político e Casa.
"""
import json, os, subprocess, sys, glob
from collections import Counter, defaultdict
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3

BAN = 'seguranca'
# votação -> (rótulo, voto que favorece a pauta punitiva)
VOTS = {
    'C:1228863-102': ('CCJ da Câmara, admissibilidade da PEC 32/2015 (10/06/2026)', 'S'),
    'S:7109': ('Senado, requerimento que separou a maioridade da PEC da Segurança (03/11/2026; sim = separar)', 'N'),
    'C:2579832-62': ('Câmara, substitutivo do PL 5582/2025, antifacção (18/11/2025)', 'S'),
    'C:2332174-59': ('Câmara, PL 1969/2022 (24/11/2026; classificado como contrário à pauta)', 'N'),
}
os.makedirs('saida', exist_ok=True)
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(),
                  region_name='auto')
BUCKET = os.environ['R2_BUCKET']


def ler(k, padrao=None):
    try: return json.loads(s3.get_object(Bucket=BUCKET, Key=k)['Body'].read())
    except Exception as e:
        print('não li', k, type(e).__name__); return padrao


bj = ler('bancadas/bancadas.json', {})
dec = (ler('bancadas/decisoes.json', {}) or {}).get('decisoes', {}) or {}
# PT e PSOL não pertencem a nenhuma bancada (decisão do James, 30/11/2026)
XP = set(bj.get('excluidos_partido') or [])
dec = {kk: d for kk, d in dec.items() if kk.split('|')[0] not in XP}
indice = json.load(open('dados/indice.json'))['p']
EX = {k for k, p in indice.items() if p.get('ex')}
votos = {}
for f in sorted(glob.glob('dados/votacoes-20*.json')):
    for v in json.load(open(f)).get('itens', []):
        if v.get('id') in VOTS:
            votos[v['id']] = {v['k'] + str(i): op for op, ids in v.get('v', {}).items() for i in ids}

membros, pend = {}, 0
for kk, d in dec.items():
    k, b = kk.split('|', 1)
    if b == BAN and d.get('d') in ('nucleo', 'aliado'): membros[k] = d['d']
for k, p in (bj.get('p') or {}).items():
    x = (p.get('b') or {}).get(BAN)
    if not x or f'{k}|{BAN}' in dec: continue
    if not x.get('t'):
        if x.get('cat') in ('nucleo', 'aliado'): membros[k] = x['cat']
    else: pend += 1
membros = {k: c for k, c in membros.items() if k in EX}
al = [x['k'] for x in ((bj.get('alinhados') or {}).get(BAN) or []) if x['k'] in EX and x['k'] not in membros]
part = lambda k: (indice.get(k) or {}).get('p') or (indice.get(k) or {}).get('s') or '?'
grp = lambda k: (indice.get(k) or {}).get('cl') or 'sem grupo'


def resumo(ks):
    return {'total': len(ks), 'por_casa': dict(Counter(k[0] for k in ks)),
            'por_categoria': dict(Counter(membros[k] for k in ks if k in membros)),
            'por_partido_camara': dict(Counter(part(k) for k in ks if k[0] == 'C').most_common()),
            'por_partido_senado': dict(Counter(part(k) for k in ks if k[0] == 'S').most_common()),
            'por_grupo_camara': dict(Counter(grp(k) for k in ks if k[0] == 'C'))}


dec_b = {kk.split('|')[0]: d.get('d') for kk, d in dec.items() if kk.endswith('|' + BAN)}
na_lista = [k for k, p in (bj.get('p') or {}).items() if (p.get('b') or {}).get(BAN)]
res_dec = {'na_lista_da_triagem': len(na_lista), 'decisoes_da_equipe': dict(Counter(dec_b.values())),
           'decisoes_de_quem_esta_na_lista': dict(Counter(dec_b.get(k, 'sem decisão') for k in na_lista)),
           'membros_fora_de_exercicio': sum(1 for k, d in dec_b.items() if d in ('nucleo', 'aliado') and k not in EX)}
res = {'gerado_bancadas': bj.get('gerado'), 'decisoes': res_dec, 'pendentes_de_triagem': pend,
       'membros_em_exercicio': resumo(list(membros)), 'alinhados_sem_pertencer': resumo(al)}
VOTO = {'S': 'sim', 'N': 'não', 'A': 'abstenção', 'O': 'obstrução', '-': 'presente sem voto'}
for vid, (rot, pro) in VOTS.items():
    vv = votos.get(vid, {})
    o = {'votacao': rot, 'voto_pro_pauta': VOTO[pro]}
    for nome, ks in (('membros', list(membros)), ('alinhados', al)):
        ks = [k for k in ks if k[0] == vid[0]]
        o[nome] = dict(Counter(VOTO.get(vv.get(k), 'não votou ou não é do colegiado') for k in ks))
    tot = Counter(vv.values())
    o['placar_total'] = {VOTO.get(a, a): n for a, n in tot.items()}
    pro_m = sum(1 for k in membros if vv.get(k) == pro)
    o['votos_pro_pauta_vindos_da_bancada'] = f"{pro_m} de {tot.get(pro, 0)}"
    res[vid] = o
txt = json.dumps(res, ensure_ascii=False, indent=1)
print(txt)
open('saida/resultado.json', 'w').write(txt + '\n')
