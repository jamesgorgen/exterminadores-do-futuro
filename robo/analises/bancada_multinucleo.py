"""Por que a triagem e a página pública contam diferente os parlamentares no núcleo de 4 bancadas ou mais. Só contagens."""
import json, os, subprocess, sys
from collections import Counter
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(), region_name='auto')
B = os.environ['R2_BUCKET']
ler = lambda k: json.loads(s3.get_object(Bucket=B, Key=k)['Body'].read())
bj, dec = ler('bancadas/bancadas.json'), ler('bancadas/decisoes.json').get('decisoes', {})
pub_ids = {b['id'] for b in json.load(open('dados/bancadas.json'))['bancadas']}
pub = json.load(open('dados/bancadas.json'))['p']
res = Counter(); por_bancada = Counter(); origem = Counter()
for k, p in bj['p'].items():
    nuc = []
    for bid, x in p['b'].items():
        d = (dec.get(f'{k}|{bid}') or {}).get('d')
        f = 'fora' if x.get('xp') else d if d else (None if x.get('t') else x.get('cat'))
        if f == 'nucleo': nuc.append((bid, 'equipe' if d else 'regra'))
    if len(nuc) < 4: continue
    res['triagem: núcleo em 4 ou mais'] += 1
    so_pub = [n for n in nuc if n[0] in pub_ids]
    publico = [bid for bid, x in (pub.get(k) or {}).get('b', {}).items() if x['cat'] == 'nucleo']
    if len(publico) >= 4: res['também na página pública'] += 1
    else:
        res['só na triagem'] += 1
        fora_pub = [bid for bid, _ in nuc if bid not in pub_ids]
        segurado = [bid for bid, o in nuc if bid in pub_ids and bid not in publico]
        for b_ in fora_pub: por_bancada['núcleo em bancada não publicada: ' + b_] += 1
        for b_ in segurado: por_bancada['núcleo retido na página (regra sem vínculo público): ' + b_] += 1
    for bid, o in nuc: origem[o] += 1
    if not any(bid == 'agro' for bid in p['b'] if (dec.get(f'{k}|agro') or {}).get('d') != 'fora'):
        res['fora do agro: bancadas ' + ', '.join(sorted(p['b']))] += 1
        res['fora do agro: núcleos em ' + ', '.join(sorted(b_ for b_, _ in nuc))] += 1
out = {'resumo': dict(res), 'motivos_da_diferenca': dict(por_bancada.most_common()), 'origem_dos_nucleos': dict(origem)}
txt = json.dumps(out, ensure_ascii=False, indent=1); print(txt)
os.makedirs('saida', exist_ok=True); open('saida/resultado.json', 'w').write(txt + '\n')
