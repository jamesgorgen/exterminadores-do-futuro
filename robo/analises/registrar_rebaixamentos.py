"""Registra como decisões da triagem os rebaixamentos de núcleo para aliado aprovados pelo James em 1/12/2026, depois da
pesquisa na web sobre os parlamentares no núcleo de 4 bancadas ou mais. Grava em bancadas/decisoes.json (com controle
de versão, como o Worker da triagem) e deixa o registro em bancadas/historico/. Só sobrescreve casos que estão sem
decisão ou com decisão de núcleo; se a equipe já tiver decidido outra coisa, mantém a decisão da equipe.
Idempotente: rodar de novo não muda nada."""
import json, os, subprocess, sys
from datetime import datetime, timezone
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3'], check=True)
import boto3
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(), region_name='auto')
B = os.environ['R2_BUCKET']
CHAVE = 'bancadas/decisoes.json'
POR = 'Claude, aprovado por James Görgen'
NOTA = 'Rebaixado de núcleo para aliado após pesquisa na web (1/12/2026): '
R = {
    'C220610|agro': 'sem vínculo econômico com o setor; atuação genérica de parlamentar de estado agrícola.',
    'C220610|seguranca': 'sem vínculo com o setor; médico, atuação pontual na pauta.',
    'C220610|educacao': 'único vínculo é empresa de treinamento profissional sem registro público de atividade.',
    'C141450|agro': 'único vínculo é imóvel rural de baixo valor declarado em mútuo.',
    'C141450|seguranca': 'atuação em trânsito (autor da Lei Seca), não em segurança pública ou armas.',
    'C141450|mineracao': 'atuação na pauta, mas a empresa de extração de gemas conta em garimpo e madeira (regra de 1/12/2026).',
    'C141450|plataformas': 'empresa de tecnologia sem atividade pública encontrada.',
    'C66385|plataformas': 'empresa de software comum, não plataforma digital.',
    'C73788|plataformas': 'empresa de tecnologia só como atividade secundária.',
    'C160621|agro': 'sem vínculo público com o setor nem atuação encontrada.',
    'C160621|madeira_garimpo': 'sem vínculo público com o setor nem atuação encontrada.',
    'C220652|financeiro': 'a administradora de benefícios é de planos de saúde e conta na saúde.',
    'C220652|educacao': 'vínculo só por atividade secundária de empresa de comunicação.',
}
agora = datetime.now(timezone.utc).isoformat()
res = {'gravadas': [], 'mantidas_decisao_da_equipe': [], 'ja_estavam': []}
for tentativa in range(5):
    o = s3.get_object(Bucket=B, Key=CHAVE)
    etag, dados = o['ETag'], json.loads(o['Body'].read())
    dec = dados.setdefault('decisoes', {})
    mud = {}
    res = {'gravadas': [], 'mantidas_decisao_da_equipe': [], 'ja_estavam': []}
    for c, motivo in R.items():
        atual = (dec.get(c) or {}).get('d')
        if atual == 'aliado': res['ja_estavam'].append(c); continue
        if atual not in (None, 'nucleo'): res['mantidas_decisao_da_equipe'].append(f'{c}: {atual}'); continue
        dec[c] = {'d': 'aliado', 'm': NOTA + motivo, 'por': POR, 'data': agora[:10]}
        mud[c] = {'d': 'aliado', 'm': NOTA + motivo}
        res['gravadas'].append(c)
    if not mud: break
    dados['atualizado'] = agora
    try:
        s3.put_object(Bucket=B, Key=CHAVE, Body=json.dumps(dados, ensure_ascii=False).encode(), ContentType='application/json', IfMatch=etag)
    except Exception as e:
        print('conflito ao gravar, tentando de novo:', type(e).__name__); continue
    s3.put_object(Bucket=B, Key=f"bancadas/historico/{agora.replace(':', '-').replace('.', '-')}-claude.json",
                  Body=json.dumps({'por': POR, 'em': agora, 'mudancas': {'decisoes': mud}}, ensure_ascii=False).encode(), ContentType='application/json')
    break
txt = json.dumps({k: (len(v) if k == 'gravadas' else v) for k, v in res.items()}, ensure_ascii=False, indent=1); print(txt)
os.makedirs('saida', exist_ok=True); open('saida/resultado.json', 'w').write(txt + '\n')
