"""Diagnóstico do comparador: mostra o que o robô extrai de cada documento e como o modo emenda o lê.

Uso: python robo/comparador/diagnostico.py camara:ID_A camara:ID_B1 [camara:ID_B2 …]
Rodado pelo workflow "Diagnóstico do comparador" (Actions > Run workflow), que tem acesso aos PDFs das Casas.
Não usa o R2 nem a IA: só baixa os PDFs, extrai o texto e roda o motor.
"""
import os, re, sys, tempfile, traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import motor
from fila import http

def baixar(ref):
    if not ref.startswith('camara:'):
        raise SystemExit('Por enquanto, o diagnóstico só aceita referências camara:ID.')
    pid = ref.split(':')[1]
    d = http(f'https://dadosabertos.camara.leg.br/api/v2/proposicoes/{pid}', json_=True)['dados']
    nome = f"{d.get('siglaTipo')} {d.get('numero')}/{d.get('ano')}"
    pdf = http(d['urlInteiroTeor'].replace('http://', 'https://'))
    with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as f:
        f.write(pdf)
    txt, ocr = motor.extrair(f.name)
    return nome, d.get('descricaoTipo', ''), txt, ocr

def mostrar(rotulo, t, n=3500):
    print(f'--- {rotulo} ({len(t)} caracteres) ---')
    print(t[:n] + ('\n[…]' if len(t) > n else ''))

def main():
    ref_a, refs_b = sys.argv[1], sys.argv[2:]
    nome_a, _, bruto_a, _ = baixar(ref_a)
    texto_a = motor.articulado(bruto_a)
    arts = motor.artigos(texto_a)
    print(f'===== VERSÃO A: {nome_a}: {len(arts)} artigos: ' + ', '.join(a['label'] for a in arts))
    print('Títulos encontrados:', [m.group(1) for m in motor.TITULOS.finditer(texto_a)][:40])
    sem_nr = re.sub(r'[”"]?\s*\((?:NR|AC)\)', '', texto_a)
    print('Artigos no modo emenda (sem "(NR)"):', ', '.join(a['label'] for a in motor.artigos(sem_nr)))
    for m in re.finditer(r'.{0,160}Art\. ?1[67]\b.{0,80}', texto_a, re.S):
        print('CONTEXTO:', repr(m.group(0)))
    for ref in refs_b:
        print('\n' + '=' * 80)
        try:
            nome, tipo, bruto, ocr = baixar(ref)
            print(f'===== VERSÃO B: {nome} ({tipo}){" [leitura óptica]" if ocr else ""}')
            corpo = motor._corpo_emenda(bruto)
            mostrar('texto antes da justificação', corpo)
            print('Caracteres não ASCII parecidos com hífen:', sorted({hex(ord(c)) for c in corpo if c in '‐‑‒–—­−'}))
            print('Comando encontrado:', (motor.CMD.search(corpo) or [None])[0])
            print('Substitutiva:', bool(motor.SUBST.search(corpo)))
            pontual = motor.eh_pontual(bruto, True)
            print('Modo emenda (pontual):', pontual)
            if pontual:
                tb, supr = motor.trecho_emenda(bruto)
                print('Supressões lidas:', supr)
                mostrar('trecho articulado da emenda', tb, 1500)
                c = motor.comparar(texto_a, tb, pontual=True, supr=supr)
            else:
                c = motor.comparar(texto_a, motor.articulado(bruto))
            print('RESULTADO:', [(i['a'], i['b'], i['cls']) for i in c['itens'] if i['cls'] != 'igual'][:30])
        except Exception as e:
            print('FALHA:', type(e).__name__, e)
            traceback.print_exc(limit=3)

if __name__ == '__main__':
    main()
