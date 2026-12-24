"""DiD empilhado, alinhado no ano da decisão, com wild bootstrap por empresa. Só numpy e pandas.

Modelo:  y = soma_k beta_k * trat * 1[k] + efeito fixo (firma x pilha) + efeito fixo (ano x pilha), referência k = -1.
Pesos:   Wing, Freedman e Hollingsworth (2024): tratada pesa 1; controle da pilha c pesa (N_c^T/N^T)/(N_c^C/N^C).
Efeito:  média de beta_0 a beta_3. Erro-padrão agrupado por empresa.
Teste:   wild bootstrap (Rademacher por empresa, com a hipótese nula imposta).

A tabela de entrada precisa das colunas: pilha, firma, ano, k, trat (0/1) e o desfecho.
"""
import numpy as np
import pandas as pd

Z90, Z95, Z80 = 1.6448536, 1.9599640, 0.8416212
Z_EQUIV80 = 2.9264054  # z(0,95) + z(0,90): 80% de poder para o IC de 90% caber em +-SESOI se o efeito é zero


def pesos(d, ref=-1):
    """Descarta pilhas sem tratadas ou sem controles em k = ref e calcula os pesos corretivos."""
    b = d.loc[d.k == ref, ["pilha", "firma", "trat"]].drop_duplicates()
    n = b.groupby(["pilha", "trat"]).size().unstack(fill_value=0).reindex(columns=[0, 1], fill_value=0)
    n = n[(n[0] > 0) & (n[1] > 0)]
    if n.empty:
        raise ValueError("nenhuma pilha tem tratadas e controles no período de referência")
    wc = (n[1] / n[1].sum()) / (n[0] / n[0].sum())
    d = d[d.pilha.isin(n.index)].copy()
    d["w"] = np.where(d.trat == 1, 1.0, d.pilha.map(wc))
    return d


# pesos do bootstrap: Rademacher (dois pontos) ou Webb (seis pontos, para poucos grupos)
SORTEIO = dict(rademacher=np.array([-1.0, 1.0]), webb=np.sqrt([.5, 1, 1.5, .5, 1, 1.5]) * [-1, -1, -1, 1, 1, 1])


def _prepara(d, y, ref, grupo):
    d = d.reset_index(drop=True)
    w = d.w.to_numpy(float)
    fp = pd.factorize(d.firma.astype(str) + "|" + d.pilha.astype(str))[0]
    ap = pd.factorize(d.ano.astype(str) + "|" + d.pilha.astype(str))[0]
    cl = pd.factorize(d[grupo])[0]
    ks = [k for k in sorted(d.k.unique()) if k != ref]
    X = np.column_stack([((d.k == k) & (d.trat == 1)).to_numpy(float) for k in ks])
    A = np.zeros((len(d), ap.max() + 1)); A[np.arange(len(d)), ap] = 1.0
    R = np.column_stack([X, A]); S = np.bincount(fp, w)

    def centra(M):  # retira o efeito fixo firma x pilha
        M = M.reshape(len(d), -1)
        m = np.column_stack([np.bincount(fp, w * M[:, j]) for j in range(M.shape[1])]) / S[:, None]
        return M - m[fp]
    return d, w, cl, ks, centra(R), centra(d[y].to_numpy(float))[:, 0], ap.max() + 1


def _soma(cl, M):
    G = cl.max() + 1
    return np.column_stack([np.bincount(cl, M[:, j], G) for j in range(M.shape[1])])


def estima(d, y, efeito=(0, 3), ref=-1, reps=999, semente=20261027, grupo="firma", sorteio="rademacher"):
    """Devolve dict com efeito médio, erro-padrão, p do wild bootstrap e a trajetória ano a ano.

    grupo = "firma" (principal) ou "pilha" (coorte da decisão); sorteio = "rademacher" ou "webb".
    """
    d, w, cl, ks, R, yy, n_ap = _prepara(pesos(d, ref), y, ref, grupo)
    ks = np.array(ks); q, G, N = len(ks), cl.max() + 1, len(d)
    H = np.linalg.pinv(R.T @ (w[:, None] * R), rcond=1e-10, hermitian=True)
    b = H @ (R.T @ (w * yy)); e = yy - R @ b
    n_pilha = d.pilha.nunique()
    # por empresa, os efeitos de ano x pilha contam; por coorte, os dois efeitos fixos estão aninhados no grupo
    K = q + n_ap - n_pilha + 1 if grupo == "firma" else q + 1
    aj = G / (G - 1) * (N - 1) / (N - K)
    esc = _soma(cl, (w * e)[:, None] * R)
    V = aj * H @ (esc.T @ esc) @ H
    lin = np.zeros(R.shape[1]); pos = (ks >= efeito[0]) & (ks <= efeito[1]); lin[:q][pos] = 1 / pos.sum()
    ef, se = lin @ b, np.sqrt(lin @ V @ lin)

    p = np.nan
    if reps:
        # modelo restrito: só as interações anteriores à referência
        c0 = np.r_[np.where(ks < ref)[0], np.arange(q, R.shape[1])]
        R0 = R[:, c0]; b0 = np.linalg.pinv(R0.T @ (w[:, None] * R0), rcond=1e-10, hermitian=True) @ (R0.T @ (w * yy))
        aj0 = R0 @ b0; r0 = yy - aj0
        # tudo é linear nos sinais por empresa: cada réplica custa um produto matriz-vetor
        qv = w * (R @ (H @ lin))
        P = _soma(cl, (w * r0)[:, None] * R); base = R.T @ (w * aj0)
        a = np.bincount(cl, qv * aj0, G); c = np.bincount(cl, qv * r0, G); Q = _soma(cl, qv[:, None] * R)
        rng = np.random.default_rng(semente); hit = 0; feitas = 0
        while feitas < reps:
            m = min(500, reps - feitas)
            s = rng.choice(SORTEIO[sorteio], (G, m))
            bs = H @ (base[:, None] + P.T @ s)
            u = a[:, None] + c[:, None] * s - Q @ bs
            t = (lin @ bs) / np.sqrt(aj * (u ** 2).sum(axis=0))
            hit += int((np.abs(t) >= abs(ef / se) - 1e-12).sum()); feitas += m
        p = (1 + hit) / (1 + reps)
    traj = pd.DataFrame({"k": ks, "att": b[:q], "se": np.sqrt(np.diag(V)[:q])})
    return dict(efeito=ef, se=se, p_wild=p, n_trat=int(d.firma[d.trat == 1].nunique()),
                n_ctrl=int(d.firma[d.trat == 0].nunique()), trajetoria=traj, cov=V[:q, :q])