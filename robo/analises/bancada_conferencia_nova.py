"""Acerto da sugestão só nas decisões novas (salvas a partir de DESDE), para confirmar a regra antes de automatizar.
Lê o histórico de salvamentos da triagem (bancadas/historico/) e compara a decisão final de cada caso novo com a
sugestão do robô. Só contagens (saída pública). Variáveis: DESDE (ISO, UTC), BANCADAS (padrão: financeiro,educacao)."""
import json, os, subprocess, sys
from collections import Counter, defaultdict
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(), region_name='auto')
B = os.environ['R2_BUCKET']
ler = lambda k: json.loads(s3.get_object(Bucket=B, Key=k)['Body'].read())
DESDE = os.environ.get('DESDE', '2026-12-01T17:30:00')
ALVO = [b for b in os.environ.get('BANCADAS', 'financeiro,educacao').split(',') if b]
bj, dec = ler('bancadas/bancadas.json'), ler('bancadas/decisoes.json').get('decisoes', {})
novas = set(); salvamentos = 0
pag = s3.get_paginator('list_objects_v2')
for pg in pag.paginate(Bucket=B, Prefix='bancadas/historico/'):
    for o in pg.get('Contents', []):
        h = ler(o['Key'])
        if (h.get('em') or '') < DESDE: continue
        salvamentos += 1
        for c in (h.get('mudancas') or {}).get('decisoes', {}): novas.add(c)
ESQ = {'PT', 'PSOL', 'PCDOB', 'PSB', 'PDT', 'REDE', 'PV'}
res = {'desde': DESDE, 'salvamentos': salvamentos, 'gerado_enquadramento': bj.get('gerado'), 'bancadas': {}}
for bid in ALVO:
    m = defaultdict(Counter); sem_sug = Counter(); n = 0; pend = 0; pend_esq = 0
    for k, p in bj['p'].items():
        x = (p.get('b') or {}).get(bid)
        if not x: continue
        c = f'{k}|{bid}'; d = (dec.get(c) or {}).get('d')
        if x.get('t') and not d:
            pend += 1
            if ''.join(ch for ch in str(p.get('s') or '').upper() if ch.isalpha()) in ESQ: pend_esq += 1
        if c not in novas or not d: continue
        n += 1
        if x.get('sug'): m[d][x['sug']] += 1
        else: sem_sug[d] += 1
    com = sum(sum(v.values()) for v in m.values())
    certo = sum(m[d][d] for d in m)
    res['bancadas'][bid] = {'decisoes_novas': n, 'com_sugestao': com, 'acerto_da_sugestao': round(certo / com, 3) if com else None,
                            'matriz_equipe_x_sugestao': {d: dict(v) for d, v in m.items()}, 'sem_sugestao_por_decisao': dict(sem_sug),
                            'pendentes_na_triagem': pend, 'pendentes_de_partidos_de_esquerda': pend_esq}
txt = json.dumps(res, ensure_ascii=False, indent=1); print(txt)
os.makedirs('saida', exist_ok=True); open('saida/resultado.json', 'w').write(txt + '\n')
