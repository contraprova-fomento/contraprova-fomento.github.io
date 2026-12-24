"""Dados simulados para ensino e teste: a resposta certa é conhecida. Nenhuma empresa real."""
import numpy as np
import pandas as pd


def simula(n=1500, efeito=0.0, selecao=0.0, base=0.30, nivel=0.0, tendencia=0.005, pilhas=range(2010, 2018), semente=1):
    """Tabela empilhada com n empresas apoiadas e n rejeitadas, de 5 anos antes a 4 anos depois da decisão.

    efeito    aumento verdadeiro na chance de inovar a partir da decisão (0.06 = 6 pontos percentuais)
    selecao   crescimento extra, por ano, que as apoiadas já teriam SEM o apoio (viés de seleção)
    base      chance média de inovar antes da decisão
    nivel     vantagem que as apoiadas já tinham desde o início
    tendencia crescimento anual comum aos dois grupos
    """
    rng = np.random.default_rng(semente); pilhas = np.array(list(pilhas)); N = 2 * n
    trat = np.repeat([1, 0], n); pilha = rng.choice(pilhas, N); jeito = rng.uniform(-0.12, 0.12, N); k = np.arange(-5, 5)
    p = base + jeito[:, None] + tendencia * k + trat[:, None] * (nivel + efeito * (k >= 0) + selecao * (k + 1))
    y = (rng.random(p.shape) < np.clip(p, 0, 1)).astype(int)
    return pd.DataFrame(dict(pilha=np.repeat(pilha, 10), firma=np.repeat([f"E{i:05d}" for i in range(N)], 10), ano=(pilha[:, None] + k).ravel(),
                             k=np.tile(k, N), trat=np.repeat(trat, 10), inovou=y.ravel()))