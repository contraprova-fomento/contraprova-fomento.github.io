"""Regra de leitura: quando um resultado sem significância é informativo?

Limite de relevância (SESOI) = r x taxa-base das rejeitadas no ano anterior à decisão. r = 15% (principal), 10% e 30%.
  com efeito            IC de 95% exclui zero E p corrigido (Holm) < 0,05 E o placebo foi aprovado
  sem efeito relevante  IC de 90% inteiro dentro de +-SESOI
  inconclusivo          nenhum dos dois
Quando o efeito existe e também cabe em +-SESOI, a leitura é "efeito pequeno".
"""
import math

import numpy as np

from .estimador import Z90, Z95, Z80, Z_EQUIV80


def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); n = len(p); out = np.empty(n); m = 0.0
    for i, j in enumerate(o):
        m = max(m, (n - i) * p[j]); out[j] = min(1.0, m)
    return out


def bh(p):
    """Benjamini-Hochberg: controla a proporção esperada de falsos achados. Complementar ao Holm."""
    p = np.asarray(p, float); n = len(p); o = np.argsort(p)[::-1]; out = np.empty(n)
    out[o] = np.minimum.accumulate(p[o] * n / np.arange(n, 0, -1)); return np.minimum(out, 1)


def placebo_aprovado(efeito_placebo, se_placebo, efeito):
    """O IC de 95% do placebo inclui zero e exclui um hiato do tamanho do efeito estimado."""
    lo, hi = efeito_placebo - Z95 * se_placebo, efeito_placebo + Z95 * se_placebo
    return bool(lo <= 0 <= hi and not lo <= efeito <= hi)


def classe(efeito, se, taxa_base, r=0.15, p_holm=None, placebo_ok=None):
    """Classe de leitura. Sem p corrigido ou sem placebo, a classe 'com efeito' não é concedida."""
    if not taxa_base or taxa_base <= 0 or not math.isfinite(taxa_base):
        return "não classificável (falta a taxa-base)"
    lim = r * taxa_base
    dentro = efeito - Z90 * se > -lim and efeito + Z90 * se < lim
    com = abs(efeito) > Z95 * se and p_holm is not None and p_holm < 0.05 and bool(placebo_ok)
    return "efeito pequeno" if com and dentro else "com efeito" if com else "sem efeito relevante" if dentro else "inconclusivo"


def mde(se, poder80=True):
    """Menor efeito detectável a 5% com 80% de poder."""
    return (Z95 + Z80) * se


def vezes_mais_dados(se, taxa_base, r=0.15):
    """Por quanto multiplicar a amostra para 80% de chance de mostrar 'sem efeito relevante', se o efeito for zero."""
    return max(1.0, (Z_EQUIV80 * se / (r * taxa_base)) ** 2)