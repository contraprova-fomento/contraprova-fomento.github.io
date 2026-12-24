"""Monta a pasta dados/ (CSV abertos) a partir dos arquivos que o site usa. Roda toda semana, depois da coleta. Só números agregados.

Formato: UTF-8, vírgula como separador e ponto decimal. O significado de cada coluna está em dados/dicionario.csv.
"""
import csv, json, pathlib

AQUI = pathlib.Path(__file__).resolve().parent
D = AQUI / 'dados'
DIC = {
    'resultados.csv': dict(versao='Origem da conta: exploratoria (bases de 02/10/2026) ou confirmatoria com a data da reestimação', desfecho='Tipo de registro no INPI', instrumento='Subvenção ou Crédito', unidade='p.p. = pontos percentuais; pedidos = número médio por empresa', taxa_base='Média das rejeitadas no ano anterior à decisão',
                           efeito='Diferença média entre aprovadas e rejeitadas nos quatro primeiros anos (k = 0 a 3)', ic95_inf='Limite inferior do intervalo de 95%', ic95_sup='Limite superior do intervalo de 95%', ic90_inf='Limite inferior do intervalo de 90%', ic90_sup='Limite superior do intervalo de 90%',
                           limite_relevancia='15% da taxa-base', p_wild='Valor p do wild bootstrap por empresa', p_holm='Valor p corrigido para 10 testes (Holm)', honest_inf='Limite inferior do intervalo de 95% robusto a desvios de tendência (HonestDiD, Mbar = 0,5); vazio na versão exploratória ou se a checagem ainda não rodou', honest_sup='Limite superior do mesmo intervalo',
                           q_bh='Valor p corrigido por Benjamini-Hochberg (complementar)', p_coorte='Valor p do wild bootstrap por coorte da decisão, com pesos de Webb; vazio na versão exploratória', leitura_10='Com efeito, sem efeito relevante ou inconclusivo, com limite de 10% da taxa-base; vazio na versão exploratória', leitura_30='Com efeito, sem efeito relevante ou inconclusivo, com limite de 30% da taxa-base; vazio na versão exploratória', leitura_base_tratadas='Leitura com 15% da taxa-base das aprovadas; vazio na versão exploratória'),
    'trajetorias.csv': dict(versao='Como em resultados.csv', desfecho='Tipo de registro no INPI', instrumento='Subvenção ou Crédito', k='Anos desde a decisão (0 = ano da decisão; -1 é a referência)', efeito='Diferença entre aprovadas e rejeitadas em relação a k = -1', ic95_inf='Limite inferior do intervalo de 95%', ic95_sup='Limite superior do intervalo de 95%'),
    'especificacoes.csv': dict(resultado='Desfecho e instrumento', variante='Forma de fazer a conta', efeito_pct_da_base='Efeito em % da taxa-base', ic95_inf='Limite inferior, em % da taxa-base', ic95_sup='Limite superior, em % da taxa-base', exclui_zero='1 = o intervalo de 95% exclui zero'),
    'pagamentos_fndct.csv': dict(dia='Data do arquivo do Portal da Transparência', pagamentos='Número de pagamentos da unidade gestora 240901', valor_total='Valor pago, em R$', pagamentos_a_finep='Pagamentos feitos à própria Finep', valor_a_finep='Valor repassado em bloco à Finep, em R$'),
    'medias_por_grupo.csv': dict(instrumento='Subvenção ou Crédito', desfecho='Tipo de registro no INPI', grupo='aprovadas ou rejeitadas', k='Anos desde a decisão', empresas_ano='Número de observações empresa x ano x decisão', media='Média ponderada (p.p. ou pedidos); pesos que equilibram as coortes', versao='Data das bases da Finep'),
}


def grava(nome, linhas):
    with open(D / nome, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(DIC[nome]); w.writerows(linhas)
        

def le(nome, padrao):
    p = AQUI / nome
    return json.loads(p.read_text(encoding='utf-8')) if p.exists() else padrao


def main():
    D.mkdir(exist_ok=True); R, H, E = le('resultados.json', None), le('historico.json', {}), le('reestimacoes.json', [])
    vs = [('exploratoria ' + R['versao_bases_finep'], R['celulas'])] + [('confirmatoria ' + e['feito_em'][:10], e['celulas']) for e in E]
    grava('resultados.csv', [[v, c['nome'], c['instr_nome'], c['unidade'], c['taxa_base'], c['efeito'], *c['ic95'], *c['ic90'], c['sesoi15'], c['p_wild'], c['p_holm'], *c.get('sensibilidade', {}).get('ic95', ['', '']), *(c.get(q, '') for q in ('q_bh', 'p_coorte', 'leitura10', 'leitura30', 'leitura_tratadas'))] for v, cs in vs for c in cs])
    grava('trajetorias.csv', [[v, c['nome'], c['instr_nome'], e['k'], e['att'], e['lb'], e['ub']] for v, cs in vs for c in cs for e in c['evento']])
    grava('especificacoes.csv', [[c['celula'], c['variante'], c['rel'], c['lb'], c['ub'], int(c['exclui_zero'])] for c in R['robustez']['curva']])
    grava('pagamentos_fndct.csv', [[d, a['n'], a['valor'], a['n_finep'], a['valor_finep']] for d, a in sorted(H.get('tesouro_dias', {}).items())])
    with open(D / 'dicionario.csv', 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['arquivo', 'coluna', 'significado']); w.writerows([a, c, s] for a, cs in DIC.items() for c, s in cs.items())
    print('dados/ atualizada:', ', '.join(sorted(p.name for p in D.glob('*.csv'))))


if __name__ == '__main__':
    main()