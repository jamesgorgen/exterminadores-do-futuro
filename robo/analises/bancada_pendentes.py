"""Quantos casos de cada bancada estão na triagem e quantos ainda não têm decisão da equipe. Só contagens (saída pública).

O número "para triagem" do registro do robô conta todos os casos marcados para triagem, inclusive os já decididos;
a lista "A conferir" da página mostra só os que ainda não têm decisão.
"""
import json, os, subprocess, sys
from collections import Counter, defaultdict
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(), region_name='auto')
B = os.environ['R2_BUCKET']
ler = lambda k: json.loads(s3.get_object(Bucket=B, Key=k)['Body'].read())
bj, dec = ler('bancadas/bancadas.json'), ler('bancadas/decisoes.json').get('decisoes', {})
res = defaultdict(lambda: {'na_triagem': 0, 'na_triagem_sem_decisao': 0, 'na_triagem_ja_decididos': Counter(), 'por_regra_sem_decisao': 0, 'motivo_dos_pendentes': Counter()})
ESQ = {'PT', 'PSOL', 'PCDOB', 'PSB', 'PDT', 'REDE', 'PV'}
for k, p in (bj.get('p') or {}).items():
    for bid, x in (p.get('b') or {}).items():
        r = res[bid]; d = (dec.get(f'{k}|{bid}') or {}).get('d')
        if x.get('t'):
            r['na_triagem'] += 1
            if d: r['na_triagem_ja_decididos'][d] += 1
            else:
                r['na_triagem_sem_decisao'] += 1
                partido = ''.join(c for c in str(p.get('s') or '').upper() if c.isalpha())
                r['motivo_dos_pendentes']['partido de esquerda' if partido in ESQ else 'sem regra mantido pela equipe' if x.get('sem_regra')
                                          else 'atua contra a pauta' if x.get('C', 0) >= 2 else 'outro (voto baixo ou sem regra automática)'] += 1
        elif not d: r['por_regra_sem_decisao'] += 1
out = {'gerado': bj.get('gerado'), 'bancadas': {b: {**v, 'na_triagem_ja_decididos': dict(v['na_triagem_ja_decididos']), 'motivo_dos_pendentes': dict(v['motivo_dos_pendentes'])} for b, v in sorted(res.items())}}
txt = json.dumps(out, ensure_ascii=False, indent=1); print(txt)
os.makedirs('saida', exist_ok=True); open('saida/resultado.json', 'w').write(txt + '\n')
