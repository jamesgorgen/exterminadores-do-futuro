"""Legislaturas da plataforma, lidas de legislaturas.json (raiz do repositório).

Uso nos robôs em Python:
    from legislatura import atual, de_data, anterior
    atual()['n']            # 57 até 31/1/2027, 58 a partir de 1/2/2027
    de_data('2025-06-10')   # legislatura que contém a data
A variável de ambiente LEGISLATURA força um número (para ensaios da virada).
"""
import datetime
import json
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = json.load(open(os.path.join(RAIZ, 'legislaturas.json'), encoding='utf-8'))
LISTA = sorted(CONFIG['legislaturas'], key=lambda l: l['n'])
MINIMO_FRENTES = CONFIG.get('minimo_frentes', 100)


def hoje():
    return datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-3))).strftime('%Y-%m-%d')


def numero(n):
    return next(l for l in LISTA if l['n'] == int(n))


def de_data(data):
    data = str(data)[:10]
    for l in LISTA:
        if l['inicio'] <= data <= l['fim']:
            return l
    return LISTA[-1] if data > LISTA[-1]['fim'] else LISTA[0]


def atual():
    forcada = os.environ.get('LEGISLATURA')
    return numero(forcada) if forcada else de_data(hoje())


def anterior(leg=None):
    leg = leg or atual()
    antes = [l for l in LISTA if l['n'] < leg['n']]
    return antes[-1] if antes else None
