"""Lê as bases públicas (Finep e INPI/BADEPI) e monta a tabela empilhada empresa x ano x decisão.

Nenhum CPF é usado: só identificadores com 12 dígitos ou mais (CNPJ), reduzidos à raiz de 8 dígitos.
"""
import glob
import io
import os
import re
import zipfile

import pandas as pd

INSTR = {"Projetos_Subvenção_Direta": "Subvencao", "Projetos_Crédito_Direto": "Credito"}
DESFECHOS = ["pat", "pat_n", "sw", "mrc", "ctt"]
VARIANTES = ["base", "limpa", "nunca", "balanceada", "nuncabal", "desloc"]
def fim(badepi):
    """Último ano usado por desfecho em cada versão da BADEPI (a 11 vai até 2024; a 12, até 2025; e assim por diante).

    Patentes = último ano menos 2 (sigilo de 18 meses); contratos = menos 1 (averbação); programas e marcas = último ano.
    Regra fixada em 24/12/2026, antes de qualquer análise com a versão 12.
    """
    u = 2013 + badepi
    return dict(pat=u - 2, pat_n=u - 2, sw=u, mrc=u, ctt=u - 1)

class FormatoMudou(Exception):
    """A base pública mudou de formato: é preciso conferir antes de estimar."""


def _confere(s, *pesos):
    """Confere os dígitos verificadores (regra do módulo 11, comum ao CPF e ao CNPJ)."""
    n = [int(c) for c in s]
    return all(n[len(p)] == (0 if (r := sum(a * b for a, b in zip(n, p)) % 11) < 2 else 11 - r) for p in pesos)


def _cnpj_valido(s):
    p = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    return _confere(s, p, [6] + p)


def _cpf_valido(s):
    return _confere(s, range(10, 1, -1), range(11, 1, -1))


def basico(s):
    """Raiz de 8 dígitos do CNPJ. Com menos de 12 dígitos, só aceita se for CNPJ válido sem os zeros da frente e não puder ser CPF."""
    s = re.sub(r"\D", "", str(s)) if pd.notna(s) else ""
    if 7 <= len(s) < 12 and _cnpj_valido(s.zfill(14)) and not _cpf_valido(s.zfill(11)):
        return s.zfill(14)[:8]
    return s.zfill(14)[:8] if len(s) >= 12 else None


def contagem(ap, na):
    """Empresas distintas por lista, instrumento e ano. É só agregado: nenhum CNPJ é guardado."""
    saida = {}
    for lista, d in (("aprovadas", ap), ("rejeitadas", na)):
        g = d.dropna(subset=["c8", "ano"]).groupby(["instr", "ano"]).c8.nunique()
        saida.update({f"{lista}|{i}|{int(a)}": int(n) for (i, a), n in g.items()})
    return saida


def sumiu(antes, agora):
    """Parte das empresas da versão anterior que desapareceu. A base é cumulativa: pode crescer, não pode esquecer."""
    return sum(max(0, n - agora.get(k, 0)) for k, n in antes.items()) / max(1, sum(antes.values()))


def _aba(xlsx, aba, colunas):
    try:
        d = pd.read_excel(xlsx, sheet_name=aba, header=None)
    except ValueError as e:
        raise FormatoMudou(f"aba {aba!r} não encontrada em {os.path.basename(str(xlsx))}") from e
    n = d.notna().sum(axis=1); i = d.index[n >= n.max() - 1][0]
    d.columns = [str(c).strip() for c in d.iloc[i]]
    falta = [c for c in colunas if c not in d.columns]
    if falta:
        raise FormatoMudou(f"colunas ausentes em {aba}: {', '.join(falta)}")
    return d.iloc[i + 1:].reset_index(drop=True)


def le_finep(contratacao, nao_aprovados, ano_max):
    """Devolve (aprovadas, rejeitadas): uma linha por projeto, com raiz do CNPJ, instrumento e ano da decisão."""
    ap = pd.concat([_aba(contratacao, a, ["CNPJ Proponente", "Data Assinatura"]).assign(instr=i) for a, i in INSTR.items()])
    ap = pd.DataFrame({"instr": ap.instr, "c8": ap["CNPJ Proponente"].map(basico),
                       "ano": pd.to_datetime(ap["Data Assinatura"], errors="coerce").dt.year})
    na = _aba(nao_aprovados, "Projetos Não Aprovados", ["CNPJ", "Instrumento", "Data do Indeferimento"])
    s = na["Instrumento"].astype(str).str.lower()
    ins = pd.Series("outro", index=na.index)
    ins[s.str.contains("créd|cred")] = "Credito"; ins[s.str.contains("subven")] = "Subvencao"; ins[s.str.contains("ict")] = "ICT"
    na = pd.DataFrame({"instr": ins, "c8": na["CNPJ"].map(basico), "ano": pd.to_datetime(na["Data do Indeferimento"], errors="coerce").dt.year})
    return ap, na[na.ano <= ano_max]  # datas no futuro são erro da base


def _csv(fonte, sufixo, colunas, blocos=False):
    """Abre <...>_<sufixo>.csv de uma pasta ou de um .zip da BADEPI."""
    if os.path.isdir(fonte):
        arq = glob.glob(os.path.join(fonte, f"*_{sufixo}.csv"))
        if not arq:
            raise FormatoMudou(f"arquivo {sufixo} não encontrado")
        f = open(arq[0], "rb")
    else:
        z = zipfile.ZipFile(fonte); nome = [n for n in z.namelist() if n.endswith(f"_{sufixo}.csv")]
        if not nome:
            raise FormatoMudou(f"arquivo {sufixo} não encontrado em {os.path.basename(fonte)}")
        f = z.open(nome[0])
    try:
        return pd.read_csv(io.BufferedReader(f), sep=";", dtype=str, encoding="latin1", usecols=colunas, chunksize=1_000_000 if blocos else None)
    except ValueError as e:
        raise FormatoMudou(f"colunas de {sufixo} mudaram: {e}") from e


def le_inpi(fontes, alvo):
    """fontes = dict(ptn=, prg=, mrc=, ctt=) com pasta ou .zip. Guarda só as empresas de `alvo`. Devolve dict de eventos."""
    alvo = set(alvo) - {None}

    def donos(tab, suf):
        partes = []
        for c in _csv(fontes[tab], suf, ["NO_PEDIDO", "NO_CNPJ_CPF"], blocos=True):
            c = c[c["NO_CNPJ_CPF"].str.len() >= 12]
            c = c.assign(c8=c["NO_CNPJ_CPF"].map(basico)); partes.append(c.loc[c.c8.isin(alvo), ["NO_PEDIDO", "c8"]])
        return pd.concat(partes).drop_duplicates()

    def anos(tab, suf, ped, col="ANO"):
        partes = [c[c["NO_PEDIDO"].isin(ped)] for c in _csv(fontes[tab], suf, ["NO_PEDIDO", col], blocos=True)]
        return pd.concat(partes).drop_duplicates("NO_PEDIDO")

    ev = {}
    d = donos("ptn", "ptn_depositante"); a = anos("ptn", "ptn_deposito", set(d.NO_PEDIDO), "DT_DEPOSITO")
    d = d.merge(a, on="NO_PEDIDO"); d["ano"] = pd.to_numeric(d.DT_DEPOSITO.str.extract(r"(\d{4})")[0], errors="coerce")
    ev["pat"] = d.dropna(subset=["ano"]).groupby(["c8", "ano"]).size().to_dict()
    for y, tab, s1, s2 in [("sw", "prg", "prg_depositante", "prg_deposito"), ("mrc", "mrc", "mrc_depositante", "mrc_deposito"),
                           ("ctt", "ctt", "ctt_cession", "ctt_certif")]:
        if y == "mrc" and str(fontes[tab]).endswith(".csv"):  # recorte já filtrado (NO_PEDIDO, c8, ANO)
            m = pd.read_csv(fontes[tab], dtype=str)
        else:
            m = donos(tab, s1); m = m.merge(anos(tab, s2, set(m.NO_PEDIDO)), on="NO_PEDIDO")
        ev[y] = set(zip(m.c8, pd.to_numeric(m.ANO, errors="coerce")))
    vazios = [y for y, e in ev.items() if len(e) < 50]
    if vazios:
        raise FormatoMudou("quase nenhum registro encontrado em: " + ", ".join(vazios))
    return ev


def empilha(ap, na, ev, variante="base", ano_ini=2004, ano_fim=2025):
    """Tratadas = 1ª aprovação no ano c; controles = rejeitadas em c no mesmo instrumento, só enquanto não aprovadas."""
    linhas = []; outro = {"Subvencao": "Credito", "Credito": "Subvencao"}
    pilhas = range(2007, 2020) if variante in ("balanceada", "nuncabal") else range(2006, ano_fim + 1)
    for instr in outro:
        a1 = ap[ap.instr == instr].groupby("c8").ano.min(); a2 = ap[ap.instr == outro[instr]].groupby("c8").ano.min()
        d1, d2 = a1.to_dict(), a2.to_dict()
        rej = na[na.instr == instr][["c8", "ano"]].dropna().drop_duplicates()
        for c in pilhas:
            trat = a1[a1 == c + (variante == "desloc")].index
            ctrl = [f for f in rej[rej.ano == c].c8.unique() if not d1.get(f, 9999) <= c + (variante == "desloc")]  # uma empresa aprovada nesta pilha nunca e tambem controle dela
            if variante in ("limpa", "nunca", "nuncabal"):
                ctrl = [f for f in ctrl if d2.get(f, 9999) > c + 4]
            if variante in ("nunca", "nuncabal"):
                ctrl = [f for f in ctrl if d1.get(f, 9999) > c + 4]
            for g, firmas in ((1, trat), (0, ctrl)):
                for f in firmas:
                    fim = 9999 if g else d1.get(f, 9999)
                    for k in range(-5, 5):
                        t = c + k
                        if ano_ini <= t <= ano_fim and t < fim:
                            n = ev["pat"].get((f, t), 0)
                            linhas.append((instr, c, f, t, k, g, int(n > 0), n, int((f, t) in ev["sw"]), int((f, t) in ev["mrc"]), int((f, t) in ev["ctt"])))
    d = pd.DataFrame(linhas, columns=["instr", "pilha", "firma", "ano", "k", "trat", *DESFECHOS])
    return d[d.k.between(-3, 3)] if variante in ("balanceada", "nuncabal") else d