"""Cópia fixa (congelamento) de uma legislatura encerrada, para o seletor do site.

Uso, na virada (31/1 para 1/2), antes da primeira execução do robô com a legislatura nova:
    python3 robo/congelar_legislatura.py 57
Copia os arquivos derivados que as páginas públicas leem de dados/ para dados/leg57/ e marca "arquivo" e "congelado"
na entrada da 57ª em legislaturas.json; a partir daí o seletor aparece no site. Os arquivos por ano
(proposicoes-AAAA, votacoes-AAAA, votacoes-simbolicas-AAAA) e os do mapa continuam só em dados/, porque não mudam de
legislatura. Não sobrescreve uma cópia que já existe, a não ser com --refazer.
"""
import datetime
import json
import os
import shutil
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Arquivos lidos pelas páginas públicas por LEG.dados() (legislatura.js) que dependem da legislatura.
ARQUIVOS = ['indice.json', 'resumo.json', 'votacoes-resumo.json', 'votos-disputadas.json', 'votacoes-chave.json',
            'proposicoes-direita.json', 'proposicoes-todas.json', 'bancadas.json', 'emendas.json', 'emendas-municipios.json',
            'posicoes.json', 'frentes-coordenacao.json', 'relatorias.json', 'biografias.json']


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not args:
        sys.exit('informe o número da legislatura, ex.: python3 robo/congelar_legislatura.py 57')
    n = int(args[0])
    cfg_path = os.path.join(RAIZ, 'legislaturas.json')
    cfg = json.load(open(cfg_path, encoding='utf-8'))
    leg = next((l for l in cfg['legislaturas'] if l['n'] == n), None)
    if not leg:
        sys.exit(f'legislatura {n} não está em legislaturas.json')
    destino = os.path.join(RAIZ, 'dados', f'leg{n}')
    if os.path.isdir(destino) and '--refazer' not in sys.argv:
        sys.exit(f'{destino} já existe (cópia fixa feita em {leg.get("congelado")}); use --refazer para substituir')
    os.makedirs(destino, exist_ok=True)
    faltam = []
    for a in ARQUIVOS:
        origem = os.path.join(RAIZ, 'dados', a)
        if os.path.exists(origem):
            shutil.copy2(origem, os.path.join(destino, a))
        else:
            faltam.append(a)
    # Confere que a cópia é mesmo da legislatura pedida.
    r = json.load(open(os.path.join(destino, 'resumo.json'), encoding='utf-8'))
    if (r.get('legislatura') or {}).get('n') != n:
        sys.exit(f'resumo.json é da legislatura {(r.get("legislatura") or {}).get("n")}, não da {n}: rode o robô antes de virar')
    leg['arquivo'] = f'dados/leg{n}/'
    leg['congelado'] = datetime.date.today().isoformat()
    json.dump(cfg, open(cfg_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    open(cfg_path, 'a', encoding='utf-8').write('\n')
    print(f'{n}ª legislatura congelada em dados/leg{n}/ ({len(ARQUIVOS) - len(faltam)} arquivos)' + (f'; sem: {", ".join(faltam)}' if faltam else ''))


if __name__ == '__main__':
    main()
