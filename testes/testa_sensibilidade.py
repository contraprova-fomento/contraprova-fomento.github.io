"""Compara o HonestDiD rodado agora com o gabarito de 16/10/2026 (R 4.5, HonestDiD 0.2.8). Uso: python testes/testa_sensibilidade.py saida.csv"""
import csv, pathlib, sys
le = lambda p: {(x['desfecho'], x['instr']): x for x in csv.DictReader(open(p, encoding='utf-8'))}
G, S = le(pathlib.Path(__file__).with_name('sensibilidade_gabarito.csv')), le(sys.argv[1]); assert set(G) == set(S) and len(G) == 10; pior = {}
for c, g in G.items():
    s = S[c]; d = {q: abs(float(s[q]) - float(g[q])) / float(g['se']) for q in ('lb0', 'ub0', 'lb', 'ub')}; pior[c] = max(d.values())
    print(*c, *(f'{q}: {float(s[q]):.5f} (gabarito {float(g[q]):.5f})' for q in d), f'maior diferença {pior[c]:.3f} erro-padrão')
    assert (float(s['lb']) > 0 or float(s['ub']) < 0) == (float(g['lb']) > 0 or float(g['ub']) < 0), c
assert max(pior.values()) < .1, pior  # a grade do pacote anda de 0,04 em 0,04 erro-padrão
print(f'HonestDiD confere nos 10 resultados; maior diferença: {max(pior.values()):.3f} erro-padrão')
