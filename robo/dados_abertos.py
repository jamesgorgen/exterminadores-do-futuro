"""Dados abertos do Observatório da Direita no Congresso: planilhas CSV (UTF-8, separador vírgula) geradas a partir
dos arquivos públicos da pasta dados/. Não usa IA nem dados privados (nada do R2, nada de familiares).

Grava em dados/abertos/:
- parlamentares.csv   parlamentares com atividade desde 2023: casa, partido, UF, em exercício, grupo, posição pelos votos, índices
- bancadas.csv        uma linha por parlamentar e bancada temática publicada: posição (núcleo ou aliado) e origem
- proposicoes.csv     projetos que fazem avançar alguma pauta da direita: data, autores, sentido, grau, pautas, conferência
- votacoes.csv        votações nominais: data, órgão, matéria, resultado, posição de cada bloco, placar
- emendas.csv         emendas individuais por parlamentar: empenhado, pago, transferências especiais, municípios
- sobre.json          data de geração e data dos dados de origem de cada planilha

Rodado pelo workflow "Atualizar dados" (diário), que também pega as bancadas e as emendas mais recentes do repositório;
só um workflow grava a pasta, para não haver conflito entre robôs. Uso: python3 robo/dados_abertos.py
"""
import csv
import datetime
import json
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, 'dados')
SAIDA = os.path.join(DADOS, 'abertos')
GRUPO = {'extrema': 'Extrema-direita', 'direita': 'Direita', 'centro': 'Centro-direita', 'esquerda': 'Esquerda', 'sp': 'Sem partido'}
CASA = {'C': 'Câmara', 'S': 'Senado'}
SN = {'S': 'Sim', 'N': 'Não'}


def ler(nome):
    try:
        with open(os.path.join(DADOS, nome), encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def gravar(nome, cab, linhas):
    with open(os.path.join(SAIDA, nome), 'w', encoding='utf-8-sig', newline='') as f:  # com BOM, para o Excel ler os acentos
        w = csv.writer(f)
        w.writerow(cab)
        w.writerows(linhas)
    return len(linhas)


def b(v):
    return 'sim' if v in (True, 1, 'True', '1') else 'não' if v in (False, 0, 'False', '0', None, '') else str(v)


def main():
    os.makedirs(SAIDA, exist_ok=True)
    sobre = {'gerado': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'), 'planilhas': {}}
    nomes = {}

    ind = ler('indice.json')
    if ind:
        linhas = []
        for k, p in sorted(ind['p'].items()):
            nomes[k] = p
            linhas.append([k, p.get('n'), CASA.get(p.get('c'), p.get('c')), p.get('s') or p.get('p'), p.get('uf'), b(p.get('ex')),
                           GRUPO.get(p.get('cl'), p.get('cl')), GRUPO.get(p.get('clp'), p.get('clp')) if p.get('clp') else '',
                           'votos' if p.get('cv') else 'partido', p.get('po', ''), p.get('ie', ''), p.get('id', ''),
                           p.get('vde', ''), p.get('vdd', ''), {'alinhado': 'vota com a direita', 'proximo': 'vota próximo da direita'}.get(p.get('al'), ''),
                           p.get('np', ''), p.get('nd', ''), p.get('nx', '')])
        n = gravar('parlamentares.csv', ['id', 'nome', 'casa', 'partido', 'uf', 'em_exercicio', 'grupo', 'grupo_pelo_partido', 'grupo_definido_por',
                                         'posicao_na_escala', 'indice_extrema_direita', 'indice_direita', 'votacoes_disputadas_extrema',
                                         'votacoes_disputadas_direita', 'selo_alinhamento', 'projetos_apresentados', 'projetos_pauta_direita',
                                         'projetos_extrema_direita'], linhas)
        sobre['planilhas']['parlamentares.csv'] = {'linhas': n, 'dados_de': ind.get('gerado')}

    ban = ler('bancadas.json')
    if ban:
        nomeb = {x['id']: x['nome'] for x in ban.get('bancadas', [])}
        linhas = []
        for k, p in sorted(ban.get('p', {}).items()):
            for bid, x in p.get('b', {}).items():
                linhas.append([k, p.get('n'), CASA.get(p.get('c'), p.get('c')), p.get('s'), p.get('uf'), GRUPO.get(p.get('g'), p.get('g')),
                               bid, nomeb.get(bid, bid), 'núcleo' if x.get('cat') == 'nucleo' else 'aliado',
                               'conferido pela equipe' if x.get('por') == 'equipe' else 'regra automática', b(x.get('vi'))])
        n = gravar('bancadas.csv', ['id', 'nome', 'casa', 'partido', 'uf', 'grupo', 'bancada_id', 'bancada', 'posicao', 'origem',
                                    'vinculo_indireto_conferido'], linhas)
        sobre['planilhas']['bancadas.csv'] = {'linhas': n, 'dados_de': ban.get('gerado')}

    prop = ler('proposicoes-direita.json')
    if prop:
        linhas = []
        for it in prop.get('itens', []):
            x = it.get('x') or {}
            linhas.append([it.get('c'), '/'.join(CASA.get(c, c) for c in it.get('k') or []), it.get('d'), it.get('e'),
                           ';'.join(it.get('a') or []), ';'.join((nomes.get(a) or {}).get('n', a) for a in it.get('a') or []),
                           ';'.join(it.get('p') or []), {'avanca': 'faz avançar', 'barra': 'vai contra'}.get(x.get('s'), x.get('s')),
                           GRUPO.get(x.get('g'), x.get('g')), ';'.join(x.get('p') or []), x.get('m', ''),
                           'equipe' if x.get('eq') else 'IA', x.get('cf', '')])
        n = gravar('proposicoes.csv', ['proposicao', 'casa', 'data', 'ementa', 'autores_id', 'autores', 'partidos', 'sentido', 'grau', 'pautas',
                                       'motivo', 'classificado_por', 'certeza_ia'], linhas)
        sobre['planilhas']['proposicoes.csv'] = {'linhas': n, 'dados_de': prop.get('gerado')}

    vot = ler('votacoes-resumo.json')
    if vot:
        linhas = []
        for v in vot.get('itens', []):
            t = v.get('t') or {}
            x = v.get('x') or {}
            linhas.append([v.get('id'), CASA.get(v.get('k'), v.get('k')), v.get('d'), 'plenário' if v.get('pl') else v.get('o'),
                           v.get('mat', ''), v.get('mp', ''), (v.get('desc') or '')[:300], (v.get('me') or '')[:300],
                           {'A': 'aprovado', 'R': 'rejeitado'}.get(v.get('res'), ''),
                           SN.get(v.get('be'), ''), SN.get(v.get('bd'), ''), SN.get(v.get('bl'), ''), SN.get(v.get('gv'), ''),
                           b(v.get('disp')), {'avanca': 'faz avançar', 'barra': 'vai contra'}.get(x.get('s'), ''), ';'.join(x.get('p') or []),
                           t.get('S', ''), t.get('N', '')])
        n = gravar('votacoes.csv', ['id', 'casa', 'data', 'orgao', 'materia_votada', 'projeto_principal', 'descricao', 'ementa', 'resultado',
                                    'extrema_direita', 'direita', 'esquerda', 'governo', 'disputada', 'sentido_da_pauta', 'pautas',
                                    'votos_sim', 'votos_nao'], linhas)
        sobre['planilhas']['votacoes.csv'] = {'linhas': n, 'dados_de': vot.get('gerado')}

    em = ler('emendas.json')
    if em:
        linhas = []
        for k, p in sorted((em.get('parl') or {}).items()):
            anos = p.get('anos') or {}
            linhas.append([k, p.get('n'), CASA.get(p.get('c'), p.get('c')), p.get('s') or p.get('p'), p.get('uf'), GRUPO.get(p.get('g'), p.get('g')),
                           p.get('emp', ''), p.get('pago', ''), p.get('pix', ''), p.get('nmun', ''),
                           anos.get('2023', ''), anos.get('2024', ''), anos.get('2025', ''), anos.get('2026', ''),
                           ';'.join(f'{a}:{v}' for a, v in (p.get('funcoes') or []))])
        n = gravar('emendas.csv', ['id', 'nome', 'casa', 'partido', 'uf', 'grupo', 'empenhado', 'pago', 'transferencias_especiais',
                                   'municipios', 'empenhado_2023', 'empenhado_2024', 'empenhado_2025', 'empenhado_2026', 'funcoes'], linhas)
        sobre['planilhas']['emendas.csv'] = {'linhas': n, 'dados_de': em.get('gerado')}

    with open(os.path.join(SAIDA, 'sobre.json'), 'w', encoding='utf-8') as f:
        json.dump(sobre, f, ensure_ascii=False, indent=1)
    print(json.dumps(sobre, ensure_ascii=False))


if __name__ == '__main__':
    main()
