# Contraprova Fomento

Avaliação aberta do fomento à inovação da Finep/FNDCT, com dados públicos e atualização automática.
Site: https://contraprova-fomento.github.io/ (in English: https://contraprova-fomento.github.io/?lang=en)

**Pergunta:** o apoio da Finep mudou o registro de patentes, marcas, programas de computador e contratos de tecnologia das empresas?
**Comparação:** empresas aprovadas contra empresas rejeitadas no mesmo ano e no mesmo instrumento (subvenção ou crédito).

## O que roda sozinho, todo dia às 6h (Brasília)
1. `coleta.py` verifica as bases da Finep, a lista da BADEPI no INPI e os pagamentos do FNDCT no Portal da Transparência.
2. Se a Finep publicou planilhas novas, `reestima.py` baixa a BADEPI em vigor e refaz os 10 resultados e as 60 especificações; `sensibilidade.R` roda a checagem HonestDiD (Rambachan e Roth, 2023; Mbar = 0,5, como no plano registrado).
3. `exporta.py` refaz os arquivos abertos da pasta `dados/`.
4. O site lê `status.json`, `historico.json` e `reestimacoes.json` e se atualiza.

Se uma base sai do ar, a última versão vista é preservada. Se o formato muda, a planilha encolhe ou mais de 1% das empresas que já estavam na base somem, nada é publicado e o motivo aparece no site, até uma pessoa conferir.

## Usar o código
Python 3.12 ou mais novo:

    pip install -r requirements.txt
    python -c "from contraprova import classe; print(classe(efeito=1.04, se=1.097, taxa_base=4.18))"

| Arquivo | O que faz |
|---|---|
| `contraprova/dados.py` | lê Finep e INPI e monta a tabela empresa x ano x decisão |
| `contraprova/estimador.py` | diferenças em diferenças empilhado, pesos corretivos e *wild bootstrap* por empresa |
| `contraprova/leitura.py` | limite de relevância, classes de leitura, Holm, placebo, efeito mínimo detectável |
| `contraprova/avalia.py` | os 10 resultados, as 6 variantes e o placebo de uma vez |
| `contraprova/simula.py` | dados simulados, com resposta conhecida, para ensino e teste |
| `monta_banco.py` | monta no seu computador o banco por empresa, a partir das bases oficiais |
| `testes/` | testes do pacote e execução dos cadernos (rodam a cada mudança) |
| `sensibilidade.R` e `sensibilidade.py` | checagem HonestDiD, com o pacote oficial do R, e gravação do resultado |
| `en.js` | versão em inglês do site; todo texto novo do `index.html` precisa de tradução aqui |

O estimador foi conferido com o pacote `fixest`, do R: efeitos idênticos e erros-padrão com diferença menor que 0,05%.

## Ensino
A pasta `ensino/` traz dois cadernos executáveis, um caso de ensino e o guia do professor, em português e em inglês. Os
cadernos abrem no Google Colab pela aba Kit aberto do site.

Teaching materials in English: `notebook_1_did_the_funding_work.ipynb`, `notebook_2_reading_not_significant.ipynb`,
`teaching_case.docx` and `instructor_guide.docx`.

## Dados
A pasta `dados/` traz os números agregados em CSV, com dicionário.
As bases são dos órgãos de origem e devem ser baixadas lá. Este repositório guarda só código próprio e números agregados: nenhum dado por empresa e nenhum CPF.

## Licença
Código sob licença MIT (arquivo `LICENSE`). Resultados de pesquisa em andamento, sujeitos a revisão; não são posição oficial de nenhum órgão.