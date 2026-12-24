"""Testes do pacote com dados simulados, em que a resposta certa é conhecida. Uso: python testes/testa.py"""
import csv, json, math, pathlib, sys
RAIZ = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(RAIZ))
from contraprova import bh, classe, estima, holm, mde, placebo_aprovado, simula, vezes_mais_dados


def placebo(d):
    return estima(d[d.k <= -1], "inovou", efeito=(-2, -1), ref=-3, reps=0)


def leitura(d):
    z, q = estima(d, "inovou", reps=499), placebo(d); b = d.loc[(d.k == -1) & (d.trat == 0), "inovou"].mean()
    ok = placebo_aprovado(q["efeito"], q["se"], z["efeito"]); return z, ok, classe(z["efeito"], z["se"], b, p_holm=z["p_wild"], placebo_ok=ok)


z, ok, l = leitura(simula(n=3000, efeito=0.08)); assert abs(z["efeito"] - 0.08) < 3 * z["se"] and ok and l == "com efeito", (z, ok, l)
z, ok, l = leitura(simula(n=8000)); assert l == "sem efeito relevante", (z, ok, l)
z, ok, l = leitura(simula(n=300)); assert l == "inconclusivo", (z, ok, l)
z, ok, l = leitura(simula(n=3000, selecao=0.03)); assert z["efeito"] > 0.04 and not ok and l == "inconclusivo", (z, ok, l)
# em 60 mundos sem efeito, o intervalo de 95% deve errar perto de 5% das vezes (até 8 erros em 60)
erros = sum(abs(r["efeito"]) > 1.96 * r["se"] for r in (estima(simula(n=300, semente=100 + s), "inovou", reps=0) for s in range(60))); assert erros <= 8, erros
assert [round(float(x), 6) for x in holm([.01, .04, .03])] == [.03, .06, .06]
assert [round(float(x), 6) for x in bh([.01, .04, .03])] == [.03, .04, .04]
d = simula(n=3000, efeito=0.08); a, b = (estima(d, "inovou", reps=499, grupo=g, sorteio=q) for g, q in (("firma", "rademacher"), ("pilha", "webb"))); assert a["efeito"] == b["efeito"] and b["p_wild"] < .1 and a["cov"].shape[0] == len(a["trajetoria"]), b["p_wild"]
assert classe(1.04, 1.097, 4.18) == "inconclusivo" and classe(1, 1, 0).startswith("não classificável")
assert math.isclose(mde(1.0), 2.8015852, rel_tol=1e-6) and 20 < vezes_mais_dados(1.097, 4.18) < 30
R = json.loads((RAIZ / "resultados.json").read_text(encoding="utf-8")); assert len(R["celulas"]) == 10 and len(R["robustez"]["curva"]) == 60
if (RAIZ / "dados" / "resultados.csv").exists():
    L = list(csv.DictReader(open(RAIZ / "dados" / "resultados.csv", encoding="utf-8"))); assert [float(x["efeito"]) for x in L[:10]] == [c["efeito"] for c in R["celulas"]]
print(f"todos os testes passaram ({erros} de 60 falsos positivos)")