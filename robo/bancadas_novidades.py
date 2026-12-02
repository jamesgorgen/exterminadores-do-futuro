"""Novidades de cada bancada temática, para os avisos da área do usuário (acompanhar uma bancada).

Lê os arquivos públicos de dados/ e grava dados/bancadas-novidades.json com, para cada bancada publicada, os itens
das últimas três semanas:
- projetos novos cuja ementa toca o setor da bancada (mesmos termos de bancadas-regras.json usados pelo robô das
  bancadas), com a classificação do observatório quando houver;
- votações nominais de projetos do setor, com o placar, a posição dos blocos e como votaram o núcleo e os aliados.

O Worker da área do usuário (cloudflare/comparador/acomp.js) lê este arquivo uma vez por hora e avisa quem acompanha
a bancada dos itens que ainda não viu. Rodado pelo workflow "Atualizar dados". Não usa IA nem dados privados.
"""
import datetime
import json
import os
import re
import unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados')
DIAS = 21
SITE = 'https://exterminadores.com.br/'
SN = {'S': 'Sim', 'N': 'Não'}


def ler(nome, padrao=None):
    try:
        with open(os.path.join(RAIZ, nome), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return padrao


def norm(s):
    s = unicodedata.normalize('NFD', str(s or '')).encode('ascii', 'ignore').decode().upper()
    return re.sub(r'\s+', ' ', re.sub(r'[^A-Z0-9 ]', ' ', s)).strip()


def corta(s, n):
    s = re.sub(r'\s+', ' ', str(s or '')).strip()
    return s if len(s) <= n else s[:n - 1].rstrip() + '…'


def main():
    regras = ler('bancadas-regras.json', {})
    pub = ler('dados/bancadas.json', {}) or {}
    publicadas = {b['id']: b['nome'] for b in pub.get('bancadas', [])}
    termos = {b['id']: [re.compile(x) for x in b.get('termos', [])] for b in regras.get('bancadas', []) if b['id'] in publicadas}
    ind = (ler('dados/indice.json', {}) or {}).get('p', {})
    hoje = datetime.date.today()
    desde = (hoje - datetime.timedelta(days=DIAS)).isoformat()

    # Projetos do setor (todos os anos, para ligar as votações) e os novos da janela
    todas = (ler('dados/proposicoes-todas.json', {}) or {}).get('itens', [])
    direita = {x['c']: x.get('x') or {} for x in (ler('dados/proposicoes-direita.json', {}) or {}).get('itens', [])}
    do_setor = {bid: set() for bid in termos}
    novos = {bid: [] for bid in termos}
    for it in todas:
        e = norm(it.get('e'))
        for bid, rx in termos.items():
            if not any(r.search(e) for r in rx):
                continue
            do_setor[bid].add(it['c'])
            if (it.get('d') or '') >= desde and not it.get('rt'):
                autores = [(ind.get(a) or {}) for a in it.get('a') or []]
                quem = ', '.join(f"{p.get('n')} ({p.get('s') or p.get('p')})" for p in autores[:2] if p.get('n')) or it.get('au') or ''
                if len(autores) > 2:
                    quem += f' e mais {len(autores) - 2}'
                x = direita.get(it['c']) or {}
                cl = ''
                if x.get('s') == 'avanca':
                    cl = ' Faz avançar a pauta da ' + ('extrema-direita.' if x.get('g') == 'extrema' else 'direita.')
                elif x.get('s') == 'barra':
                    cl = ' Vai contra a pauta da direita.'
                novos[bid].append({'id': 'p:' + it['c'], 'tipo': 'proj', 'data': it.get('d'),
                                   'texto': corta(f"Novo projeto: {it['c']}{', de ' + quem if quem else ''}. {corta(it.get('e'), 220)}{cl}", 420),
                                   'url': SITE + '?p=' + it['c'].replace(' ', '%20')})

    # Votações nominais da janela ligadas a projetos do setor
    membros = {bid: {} for bid in termos}
    for k, p in (pub.get('p') or {}).items():
        for bid, x in (p.get('b') or {}).items():
            if bid in membros:
                membros[bid][k] = x.get('cat')
    votos = {bid: [] for bid in termos}
    anos = sorted({hoje.year, (hoje - datetime.timedelta(days=DIAS)).year})
    for a in anos:
        for v in (ler(f'dados/votacoes-{a}.json', {}) or {}).get('itens', []):
            if (v.get('d') or '') < desde:
                continue
            proj = v.get('ck') or v.get('mp') or v.get('mat')
            vv = v.get('v') or {}
            casa = v.get('k')
            for bid in termos:
                if proj not in do_setor[bid] and not any(r.search(norm(v.get('me'))) for r in termos[bid]):
                    continue
                cont = {'nucleo': {'S': 0, 'N': 0}, 'aliado': {'S': 0, 'N': 0}}
                for voto in ('S', 'N'):
                    for pid in vv.get(voto, []):
                        cat = membros[bid].get(f'{casa}{pid}')
                        if cat in cont:
                            cont[cat][voto] += 1
                total = {voto: len(vv.get(voto, [])) for voto in ('S', 'N')}
                onde = 'no plenário' if v.get('pl') else f"na comissão {v.get('o')}"
                res = {'A': 'aprovado', 'R': 'rejeitado'}.get(v.get('res'), '')
                blocos = '; '.join(f'{n}: {SN[v[c]]}' for n, c in (('extrema-direita', 'be'), ('direita', 'bd'), ('esquerda', 'bl')) if v.get(c) in SN)
                banc = '; '.join(f"{'núcleo' if c == 'nucleo' else 'aliados'} da bancada: {x['S']} Sim e {x['N']} Não"
                                 for c, x in cont.items() if x['S'] + x['N'])
                desc = corta(v.get('ab') or v.get('desc') or '', 160)
                texto = (f"Votação {onde} ({'Câmara' if casa == 'C' else 'Senado'}) sobre {proj}: {desc}"
                         f"{' Resultado: ' + res if res else ''} ({total['S']} a {total['N']}). {blocos + '. ' if blocos else ''}{banc + '.' if banc else ''}")
                votos[bid].append({'id': 'v:' + v['id'], 'tipo': 'vot', 'data': v.get('d'), 'texto': corta(texto, 480),
                                   'url': SITE + '?v=' + v['id']})

    saida = {'gerado': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'dias': DIAS, 'bancadas': {}}
    for bid, nome in publicadas.items():
        if bid not in termos:
            continue
        itens = sorted(novos[bid] + votos[bid], key=lambda x: (x['data'] or '', x['id']), reverse=True)[:80]
        saida['bancadas'][bid] = {'nome': nome, 'itens': itens}
    with open(os.path.join(DADOS, 'bancadas-novidades.json'), 'w', encoding='utf-8') as f:
        json.dump(saida, f, ensure_ascii=False, separators=(',', ':'))
    print({bid: (len(novos[bid]), len(votos[bid])) for bid in termos})


if __name__ == '__main__':
    main()
