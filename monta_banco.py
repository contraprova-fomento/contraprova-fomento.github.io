"""Monta no SEU computador o banco empresa x ano x decisão, a partir das bases oficiais que você baixou.

O banco não é distribuído aqui porque a licença de redistribuição das bases de origem não está confirmada.
Baixe: Contratação e Não Aprovados (site da Finep) e os quatro .zip da BADEPI (site do INPI: patentes, programas, marcas, contratos).
Uso: python monta_banco.py Contratacao.xlsx Nao_Aprovados.xlsx ptn.zip prg.zip mrc.zip ctt.zip banco.csv
Colunas: instr, pilha (ano da decisão), firma (raiz do CNPJ), ano, k (anos desde a decisão), trat (1 = aprovada), pat, pat_n, sw, mrc, ctt.
"""
import datetime, sys


def main(a):
    if len(a) != 7:
        print(__doc__); return 2
    from contraprova.dados import empilha, le_finep, le_inpi
    ap, na = le_finep(a[0], a[1], datetime.date.today().year)
    ev = le_inpi(dict(zip(('ptn', 'prg', 'mrc', 'ctt'), a[2:6])), set(ap.c8) | set(na.c8))
    d = empilha(ap, na, ev); d.to_csv(a[6], index=False); print(f'{len(d)} linhas e {d.firma.nunique()} empresas em {a[6]}')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))