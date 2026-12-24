"""Refaz a avaliação inteira: 10 resultados, 6 variantes, placebo e leitura. Devolve um dicionário pronto para o site."""
import numpy as np

from .dados import DESFECHOS, VARIANTES, empilha, fim as fim_da_versao
from .estimador import Z90, Z95, estima
from .leitura import bh, classe, holm, placebo_aprovado

NOMES = dict(pat="Patentes (algum depósito)", pat_n="Patentes (nº de pedidos)", sw="Programas de computador", mrc="Marcas", ctt="Contratos de tecnologia")
INS = dict(Subvencao="Subvenção", Credito="Crédito")


def _f(v, n=3):
    return None if v is None or not np.isfinite(v) else round(float(v), n)


def linhas_sensibilidade(y, i, z):
    """Coeficientes e covariâncias da trajetória, no formato que o sensibilidade.R lê (HonestDiD)."""
    t = z["trajetoria"]; ks = [int(k) for k in t.k]
    return [[y, i, a, repr(float(t.att.iloc[m])), b, repr(float(z["cov"][m, n]))] for m, a in enumerate(ks) for n, b in enumerate(ks)]


def avalia(ap, na, ev, badepi, reps=999):
    cel, curva, sens = [], [], []; fim = fim_da_versao(badepi)
    for v in VARIANTES:
        D = empilha(ap, na, ev, v, ano_fim=max(2025, 2013 + badepi))
        for y in DESFECHOS:
            for i in INS:
                d = D[(D.instr == i) & (D.ano <= fim[y])]; esc = 1 if y == "pat_n" else 100
                tb = D.loc[(D.instr == i) & (D.k == -1) & (D.trat == 0), y].mean() * esc
                if v == "base":
                    z = estima(d, y, reps=reps); t = z["trajetoria"]
                    sens += linhas_sensibilidade(y, i, z)
                    wb = estima(d, y, reps=reps, grupo="pilha", sorteio="webb"); tt = D.loc[(D.instr == i) & (D.k == -1) & (D.trat == 1), y].mean() * esc
                    # decisão fictícia: só anos anteriores à decisão, referência k = -3, "efeito" = média de k = -2 e -1
                    q = estima(d[d.k <= -1], y, efeito=(-2, -1), ref=-3, reps=0)
                    cel.append(dict(desfecho=y, nome=NOMES[y], instr=i, instr_nome=INS[i], unidade="pedidos" if y == "pat_n" else "p.p.",
                                    n_trat=z["n_trat"], n_ctrl=z["n_ctrl"], taxa_base=tb, taxa_base_tratadas=tt, p_coorte=wb["p_wild"], efeito=z["efeito"] * esc, se=z["se"] * esc, p_wild=z["p_wild"],
                                    placebo=q["efeito"] * esc, placebo_se=q["se"] * esc, evento=[
                                        dict(k=int(r.k), att=_f(r.att * esc), lb=_f((r.att - Z95 * r.se) * esc), ub=_f((r.att + Z95 * r.se) * esc)) for r in t.itertuples()]))
                else:
                    z = estima(d, y, reps=0)
                e, s = z["efeito"] * esc, z["se"] * esc
                curva.append(dict(desfecho=y, instr=i, variante=v, efeito=_f(e), lb=_f(e - Z95 * s), ub=_f(e + Z95 * s), rel=_f(100 * e / tb, 1)))
    ps = [c["p_wild"] for c in cel]
    for c, h, fdr in zip(cel, holm(ps), bh(ps)):
        ok = placebo_aprovado(c["placebo"], c["placebo_se"], c["efeito"]); e, s, tb = c["efeito"], c["se"], c["taxa_base"]
        meus = [x for x in curva if x["desfecho"] == c["desfecho"] and x["instr"] == c["instr"]]
        c.update(p_holm=_f(h), q_bh=_f(fdr), placebo_ok=ok, leitura_tratadas=classe(e, s, c["taxa_base_tratadas"], .15, h, ok), leitura=classe(e, s, tb, .15, h, ok), leitura10=classe(e, s, tb, .10, h, ok), leitura30=classe(e, s, tb, .30, h, ok),
                 sesoi15=_f(.15 * tb), ic95=[_f(e - Z95 * s), _f(e + Z95 * s)], ic90=[_f(e - Z90 * s), _f(e + Z90 * s)], positivas=sum(x["efeito"] > 0 for x in meus),
                 placebo_ic95=[_f(c["placebo"] - Z95 * c["placebo_se"]), _f(c["placebo"] + Z95 * c["placebo_se"])])
        for q in ("taxa_base", "taxa_base_tratadas", "p_coorte", "efeito", "se", "p_wild", "placebo", "placebo_se"):
            c[q] = _f(c[q])
    return dict(celulas=cel, curva=curva, n_specs=len(curva), positivas=sum(x["efeito"] > 0 for x in curva),
                exclui_zero=sum(x["lb"] > 0 or x["ub"] < 0 for x in curva), badepi=badepi, fim=fim, reps=reps, sensibilidade_entrada=sens)