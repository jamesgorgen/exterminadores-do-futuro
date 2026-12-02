# Decisões da equipe que se contradizem: PDLs que sustam o mesmo ato e projetos com ementa quase igual, com graus diferentes.
# Uso: python3 robo/analises/grau_divergencias.py  (lista os grupos para a equipe padronizar na página de revisão)
import json,glob,re,unicodedata,itertools,collections
cor=json.load(open('correcoes.json'))['correcoes']; ia=json.load(open('dados/classificacoes.json'))['c']
em={}
for f in glob.glob('dados/proposicoes-20*.json'):
    for x in json.load(open(f))['itens']: em[x['c']]=x.get('e') or ''
def gab(k,c):
    a=ia.get(k) or {}
    s=c['s'] if 's' in c else (a.get('s') or ('avanca' if (a.get('fora') or c.get('g') or c.get('p')) else ''))
    if s!='avanca': return 'contra' if s=='barra' else 'fora'
    return 'extrema' if (c.get('g') or a.get('g') or 'direita')=='extrema' else 'direita'
def norm(s): return re.sub(r'[^a-z0-9 ]',' ',unicodedata.normalize('NFD',s.lower()).encode('ascii','ignore').decode())
STOP=set('a o e de da do das dos para com em no na nos nas que por ao aos as os um uma lei n decreto altera dispoe sobre outras providencias 1940 7 dezembro codigo penal art se dar'.split())
casos={k:(gab(k,c),em[k]) for k,c in cor.items() if isinstance(c,dict) and not c.get('lote') and em.get(k)}
tok={k:set(w for w in norm(e).split() if w not in STOP and len(w)>2) for k,(g,e) in casos.items()}
ato={}
for k,(g,e) in casos.items():
    m=re.search(r'(portaria|resolucao|decreto|instrucao normativa|nota tecnica)\D{0,60}?\bn\s+(\d{1,3}(?: \d{3})*)\b.{0,30}?\b((?:19|20)\d\d)\b',norm(e)) if k.startswith('PDL') else None
    if m: ato[k]=(m.group(1)[:5],m.group(2).replace(' ',''),m.group(3))
grupos=[]; ks=sorted(casos)
pares=[]
for a,b in itertools.combinations(ks,2):
    ga,gb=casos[a][0],casos[b][0]
    if ga==gb: continue
    mesmo = a in ato and ato.get(a)==ato.get(b)
    j=len(tok[a]&tok[b])/max(1,len(tok[a]|tok[b]))
    if mesmo or (j>=0.7 and not (a.startswith('PDL') and b.startswith('PDL'))): pares.append((a,b,ga,gb,round(j,2),mesmo))
print(len(pares))
# agrupa em componentes
pai={}
def f(x):
    while pai.get(x,x)!=x: x=pai[x]
    return x
for a,b,*_ in pares: pai[f(a)]=f(b)
comp=collections.defaultdict(set)
for a,b,*_ in pares: comp[f(a)].update([a,b])
out=[]
for c in comp.values():
    out.append(sorted(c))
pass
print(len(out))
for g in out:
    print('---'); [print(' ',k,casos[k][0],'|',casos[k][1][:150]) for k in g]
