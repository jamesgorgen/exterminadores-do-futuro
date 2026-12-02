"""Frentes parlamentares coordenadas por cada deputado, para a ficha do parlamentar.

Consulta a API de dados abertos da Câmara (frentes da legislatura atual e os membros de cada uma) e grava
dados/frentes-coordenacao.json só com os coordenadores: filiação simples não entra, porque quase todo deputado
assina centenas de frentes e ela diz pouco; coordenar é criar a frente e responder por ela. A Câmara lista só
deputados, então senadores de frentes mistas não aparecem.

Rodado pelo workflow "Atualizar dados". Não usa IA. Se a API falhar, o arquivo anterior é mantido.
Na nova legislatura (fev/2027), trocar LEGISLATURA para 58: as frentes precisam ser registradas de novo.
"""
import datetime
import json
import os
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, 'dados', 'frentes-coordenacao.json')
API = 'https://dadosabertos.camara.leg.br/api/v2'
LEGISLATURA = 57
CABECALHO = {'accept': 'application/json', 'User-Agent': 'observatorio-da-direita/1.0 (exterminadores.com.br)'}


def obter(caminho, parametros=None):
    url = API + caminho + ('?' + urllib.parse.urlencode(parametros) if parametros else '')
    for tentativa in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=CABECALHO), timeout=60) as r:
                return json.load(r)['dados']
        except Exception:
            time.sleep(3 * (tentativa + 1))
    raise RuntimeError('API da Câmara indisponível: ' + url)


def main():
    frentes, pagina = [], 1
    while True:
        lote = obter('/frentes', {'idLegislatura': LEGISLATURA, 'itens': 100, 'pagina': pagina})
        if not lote:
            break
        frentes += lote
        pagina += 1
    if not frentes:
        raise RuntimeError('nenhuma frente retornada')

    def coordenadores(f):
        return f, [m for m in obter(f"/frentes/{f['id']}/membros") if m.get('codTitulo') != 1004]

    p = {}
    with ThreadPoolExecutor(6) as ex:
        for f, cs in ex.map(coordenadores, frentes):
            for m in cs:
                p.setdefault('C' + str(m['id']), []).append([f['id'], (f.get('titulo') or '').strip(), m.get('titulo') or 'Coordenador'])
    for k in p:
        p[k].sort(key=lambda x: x[1])
    saida = {'gerado': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
             'legislatura': LEGISLATURA, 'frentes': len(frentes), 'p': dict(sorted(p.items()))}
    with open(SAIDA, 'w', encoding='utf-8') as fh:
        json.dump(saida, fh, ensure_ascii=False, separators=(',', ':'))
    print(f'{len(frentes)} frentes, {sum(len(v) for v in p.values())} coordenações, {len(p)} deputados')


if __name__ == '__main__':
    main()
