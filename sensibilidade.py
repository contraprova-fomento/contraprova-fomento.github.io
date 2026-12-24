"""Leva o resultado do sensibilidade.R (HonestDiD) para reestimacoes.json e retira a checagem da fila.

Um sinal só "resiste" se o intervalo robusto (Mbar = 0,5) excluir zero do mesmo lado do efeito estimado.
Uso: python sensibilidade.py sensibilidade_saida.csv
"""
import csv, json, math, pathlib, sys

AQUI = pathlib.Path(__file__).resolve().parent


def junta(celulas, linhas):
    L = {(x['desfecho'], x['instr']): x for x in linhas}
    if set(L) != {(c['desfecho'], c['instr']) for c in celulas}:
        raise ValueError('a checagem não cobre os mesmos resultados da reestimação')
    for c in celulas:
        x = L[c['desfecho'], c['instr']]; esc = 1 if c['unidade'] == 'pedidos' else 100
        lb, ub, lb0, ub0 = (float(x[q]) * esc for q in ('lb', 'ub', 'lb0', 'ub0'))
        if not all(map(math.isfinite, (lb, ub, lb0, ub0))) or lb >= ub:
            raise ValueError(f"intervalo inválido em {c['nome']} ({c['instr_nome']})")
        if max(abs(lb0 - c['ic95'][0]), abs(ub0 - c['ic95'][1])) > .02 * (c['ic95'][1] - c['ic95'][0]) + .001:
            raise ValueError(f"o intervalo original do R não bate com o do Python em {c['nome']} ({c['instr_nome']})")
        c['sensibilidade'] = dict(mbar=float(x['mbar']), ic95=[round(lb, 3), round(ub, 3)], resiste=bool(lb > 0 and c['efeito'] > 0 or ub < 0 and c['efeito'] < 0))


def main(saida):
    p = AQUI / 'reestimacoes.json'; H = json.loads(p.read_text(encoding='utf-8')); L = list(csv.DictReader(open(saida, encoding='utf-8')))
    if {x['versao'] for x in L} != {H[-1]['feito_em']}:
        raise ValueError('a checagem é de outra versão')
    junta(H[-1]['celulas'], L); p.write_text(json.dumps(H, ensure_ascii=False, indent=1), encoding='utf-8')
    (AQUI / 'sensibilidade_entrada.csv').unlink(missing_ok=True)
    print('checagem HonestDiD incluída:', sum(c['sensibilidade']['resiste'] for c in H[-1]['celulas']), 'de', len(L), 'resistem')


if __name__ == '__main__':
    main(sys.argv[1])
