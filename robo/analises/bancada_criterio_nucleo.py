"""O que separa núcleo de aliado nas decisões da equipe. Só contagens e regras, sem nomes (a saída é pública).

Para cada bancada com decisões suficientes, compara a frequência de cada sinal entre quem a equipe pôs no núcleo e
quem pôs como aliado, acha o melhor corte de um sinal só e ajusta uma árvore de decisão rasa (profundidade 2 e 3),
com acerto medido por validação cruzada. Faz o mesmo com todas as bancadas juntas.
Também mede, para "pertence ou não" (núcleo ou aliado contra fora), a mesma coisa.
Sinais lidos das evidências de bancadas/bancadas.json (as mesmas de bancada_teste_regra.py) e das notas V, A, E e C do robô.
"""
import json, os, re, subprocess, sys
from collections import Counter, defaultdict
subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', 'boto3', 'scikit-learn'], check=True)
import boto3
import numpy as np
from sklearn.tree import DecisionTreeClassifier, export_text
from sklearn.model_selection import cross_val_score, StratifiedKFold

os.makedirs('saida', exist_ok=True)
s3 = boto3.client('s3', endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID'].strip()}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ['R2_ACCESS_KEY_ID'].strip(), aws_secret_access_key=os.environ['R2_SECRET_ACCESS_KEY'].strip(),
                  region_name='auto')
BUCKET = os.environ['R2_BUCKET']
ler = lambda k: json.loads(s3.get_object(Bucket=BUCKET, Key=k)['Body'].read())
bj = ler('bancadas/bancadas.json')
dec = ler('bancadas/decisoes.json').get('decisoes', {})
RX_PCT = re.compile(r'em (\d+)% de ([\d.]+) votos')
RX_CH = re.compile(r'em (\d+)% de (\d+) votações-chave')
ESQ = {'PT', 'PSOL', 'PCDOB', 'PSB', 'PDT', 'REDE', 'PV'}

NOMES = ['vinculo_V', 'atuacao_A', 'especifica_E', 'contra_C', 'autoria', 'relatoria', 'comissao', 'frente', 'emp_propria', 'bens',
         'familiares', 'doacoes', 'identidade', 'emendas', 'tema_projetos', 'voto_pct', 'n_votos', 'chave_pct', 'senado',
         'extrema', 'direita', 'centro', 'esquerda_partido', 'tem_vinculo']


def feat(p, x):
    f = dict.fromkeys(NOMES, 0.0)
    f['vinculo_V'], f['atuacao_A'], f['especifica_E'], f['contra_C'] = x.get('V', 0), x.get('A', 0), x.get('E', 0), x.get('C', 0)
    f['voto_pct'] = -1; f['chave_pct'] = -1
    for e in x.get('ev', []):
        dim, pts, tipo, txt = e[0], e[1], e[2], e[3] or ''
        priv = len(e) > 5 and e[5]
        if tipo == 'Votos':
            m = RX_PCT.search(txt)
            if m: f['voto_pct'], f['n_votos'] = int(m.group(1)), float(m.group(2))
            continue
        if tipo == 'Votações-chave':
            m = RX_CH.search(txt)
            if m: f['chave_pct'] = int(m.group(1))
            continue
        if not pts: continue
        if tipo == 'Projeto alinhado à pauta': f['autoria'] += 1
        elif tipo == 'Projetos sobre o tema': f['tema_projetos'] += 1
        elif tipo == 'Relatorias sobre o tema': f['relatoria'] += 1
        elif tipo == 'Comissões': f['comissao'] += 1
        elif tipo == 'Frentes parlamentares': f['frente'] += 1
        elif tipo.startswith('Emendas'): f['emendas'] += 1
        elif tipo == 'Doações de campanha de sócios de empresas do setor': f['doacoes'] += 1
        elif tipo in ('Ocupação declarada ao TSE', 'Nome de urna'): f['identidade'] += 1
        elif dim == 'V' and priv: f['familiares'] += 1
        elif dim == 'V' and tipo.startswith('Empresa'): f['emp_propria'] += 1
        elif dim == 'V' and tipo.startswith('Bem'): f['bens'] += 1
    g = p.get('g') or ''
    f['senado'] = 1.0 if (p.get('c') or '') == 'S' else 0.0
    f['extrema'], f['direita'], f['centro'] = float(g == 'extrema'), float(g == 'direita'), float(g in ('centro', 'centro-direita'))
    f['esquerda_partido'] = float(re.sub(r'[^A-Z]', '', str(p.get('s') or '').upper()) in ESQ)
    f['tem_vinculo'] = float(f['vinculo_V'] > 0)
    return f


def dados(bancadas, classes):
    X, y = [], []
    for k, p in (bj.get('p') or {}).items():
        for bid, x in (p.get('b') or {}).items():
            if bid not in bancadas: continue
            d = (dec.get(f'{k}|{bid}') or {}).get('d')
            if d not in classes: continue
            f = feat(p, x)
            X.append([f[n] for n in NOMES]); y.append(classes[d])
    return np.array(X, dtype=float), np.array(y)


def melhor_corte(X, y):
    melhor = None
    for j, n in enumerate(NOMES):
        for c in sorted(set(X[:, j])):
            for sentido in ('>=', '<'):
                pred = (X[:, j] >= c) if sentido == '>=' else (X[:, j] < c)
                ac = (pred.astype(int) == y).mean()
                if not melhor or ac > melhor[0]: melhor = (ac, f'{n} {sentido} {c:g}')
    return {'regra': f'é da classe positiva se {melhor[1]}', 'acerto': round(melhor[0], 3)}


def analisar(bancadas, classes, rotulo_pos):
    X, y = dados(bancadas, classes)
    if len(y) < 20 or len(set(y)) < 2 or min(Counter(y).values()) < 5: return {'casos': len(y), 'insuficiente': True}
    pos, neg = X[y == 1], X[y == 0]
    tab = {}
    for j, n in enumerate(NOMES):
        if n in ('voto_pct', 'chave_pct'):
            a, b = pos[:, j][pos[:, j] >= 0], neg[:, j][neg[:, j] >= 0]
            tab[n] = {'media_' + rotulo_pos: round(a.mean(), 1) if len(a) else None, 'media_outros': round(b.mean(), 1) if len(b) else None,
                      'com_dado_' + rotulo_pos: f'{len(a)}/{len(pos)}', 'com_dado_outros': f'{len(b)}/{len(neg)}'}
        elif n in ('vinculo_V', 'atuacao_A', 'especifica_E', 'contra_C', 'n_votos'):
            tab[n] = {'media_' + rotulo_pos: round(pos[:, j].mean(), 2), 'media_outros': round(neg[:, j].mean(), 2)}
        else:
            tab[n] = {'pct_' + rotulo_pos: round(100 * (pos[:, j] > 0).mean()), 'pct_outros': round(100 * (neg[:, j] > 0).mean())}
    base = max(Counter(y).values()) / len(y)
    cv = StratifiedKFold(5, shuffle=True, random_state=1)
    arv = {}
    for prof in (2, 3):
        m = DecisionTreeClassifier(max_depth=prof, min_samples_leaf=5, random_state=1)
        ac = cross_val_score(m, X, y, cv=cv).mean()
        m.fit(X, y)
        arv[f'profundidade_{prof}'] = {'acerto_validacao_cruzada': round(ac, 3),
                                        'arvore': export_text(m, feature_names=NOMES, class_names=['outros', rotulo_pos], decimals=1),
                                        'importancia': {n: round(v, 3) for n, v in sorted(zip(NOMES, m.feature_importances_), key=lambda t: -t[1]) if v > 0.01}}
    return {'casos': len(y), 'contagem': {rotulo_pos: int((y == 1).sum()), 'outros': int((y == 0).sum())},
            'acerto_chutando_a_maioria': round(base, 3), 'melhor_sinal_unico': melhor_corte(X, y), 'arvores': arv, 'sinais': tab}


ban = sorted({kk.split('|', 1)[1] for kk in dec})
res = {'gerado_enquadramento': bj.get('gerado'), 'nucleo_x_aliado': {}, 'membro_x_fora': {}}
for b in ban + ['todas']:
    alvo = set(ban) if b == 'todas' else {b}
    res['nucleo_x_aliado'][b] = analisar(alvo, {'nucleo': 1, 'aliado': 0}, 'nucleo')
    res['membro_x_fora'][b] = analisar(alvo, {'nucleo': 1, 'aliado': 1, 'fora': 0}, 'membro')
txt = json.dumps(res, ensure_ascii=False, indent=1)
print(txt)
open('saida/resultado.json', 'w').write(txt + '\n')
