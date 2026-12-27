"""Coleta semanal do Contraprova Fomento (roda no GitHub Actions toda segunda-feira; também roda à mão).

Para cada fonte pública, verifica se está no ar, baixa o que houver de novo e registra o resultado em
status.json (situação atual) e historico.json (uma linha por execução + série semanal do Tesouro).
Nenhum dado bruto é gravado no repositório: só datas, tamanhos, impressões digitais (SHA-256) e agregados.

Fontes:
  finep    planilhas Contratação, Liberação e Não Aprovados (site de transparência da Finep)
  inpi     página da BADEPI (detecta nova versão pela lista de arquivos publicada)
  tesouro  pagamentos diários do FNDCT (UG 240901) no Portal da Transparência

Uso: python coleta.py            (só biblioteca padrão; Python 3.10+)
"""
import csv, datetime as dt, hashlib, io, json, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile

AQUI = pathlib.Path(__file__).resolve().parent
ST, HI, BASES = AQUI / 'status.json', AQUI / 'historico.json', AQUI / '_bases'  # _bases é temporária, nunca publicada
UA = {'User-Agent': 'contraprova-fomento-coleta/1.0 (pesquisa academica; dados abertos)'}
HOJE = dt.date.today()
FINEP_PAGINAS = ['https://www.finep.gov.br/transparencia-finep/paineis-e-downloads/central-de-downloads',  # endereço novo (dez/2026)
                 'https://legacy.finep.gov.br/transparencia-finep/dados-abertos-finep',
                 'http://www.finep.gov.br/transparencia-finep/dados-abertos-finep']
FINEP_ARQ = {'contratacao': re.compile(r'contrata', re.I), 'liberacao': re.compile(r'libera', re.I),
             'nao_aprovados': re.compile(r'n[aã]o[_\s-]*aprovad', re.I)}
INPI_PAGINA = 'https://www.gov.br/inpi/pt-br/inpi-data/dados-e-series-temporais/badepi'
TESOURO_URL = 'https://portaldatransparencia.gov.br/download-de-dados/despesas/{}'
UG = '240901'


def get(url, timeout=120, tent=3):
    erro = None
    for i in range(tent):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.status, r.read(), r.geturl()
        except urllib.error.HTTPError as e:
            if e.code in (403, 404, 410):
                return e.code, b'', url
            erro = f'HTTP {e.code}'
        except Exception as e:  # rede instável: tenta de novo
            erro = type(e).__name__
        time.sleep(10 * (i + 1))
    return None, erro.encode() if erro else b'', url


def sha(b):
    return hashlib.sha256(b).hexdigest()


def le(arq, padrao):
    try:
        return json.loads(arq.read_text(encoding='utf-8'))
    except Exception:
        return padrao


def finep(ant):
    """Procura as três planilhas na página de dados abertos da Finep e compara com a última versão vista."""
    # fora do ar não pode apagar a memória da última versão vista nem uma reestimação pendente
    memoria = {k: ant[k] for k in ('arquivos', 'reestimar', 'reestimacao') if k in ant}
    fora = dict(situacao='indisponivel', detalhe='Site da Finep não respondeu')
    for pag in FINEP_PAGINAS:
        cod, html, final = get(pag)
        if cod != 200:
            continue
        txt = html.decode('utf-8', 'ignore')
        if re.search(r'manuten[cç][aã]o', txt[:5000], re.I):
            fora = dict(situacao='indisponivel', detalhe='Site de transparência da Finep em manutenção', pagina=final)
            continue
        links = {}
        for href in re.findall(r'href="([^"]+[.-]xlsx[^"]*)"', txt, re.I):
            href = urllib.parse.unquote(href.replace('&amp;', '&'))
            url = urllib.parse.quote(urllib.parse.urljoin(final, href), safe=":/?&=%#+")
            for nome, pad in FINEP_ARQ.items():
                if pad.search(href.rsplit('/', 1)[-1]) and nome not in links:
                    links[nome] = url
        if not links:
            fora = dict(situacao='indisponivel', detalhe='Página no ar, mas sem as planilhas', pagina=final)
            continue
        arqs, novo = {}, False
        for nome, url in links.items():
            c, b, _ = get(url, timeout=600)
            if c != 200 or not b:
                arqs[nome] = {**ant.get('arquivos', {}).get(nome, {}), 'url': url, 'situacao': 'falhou'}
                continue
            if b[:2] != b'PK':  # página de erro no lugar da planilha
                arqs[nome] = {**ant.get('arquivos', {}).get(nome, {}), 'url': url, 'situacao': 'falhou'}
                continue
            h = sha(b)
            mudou = h != ant.get('arquivos', {}).get(nome, {}).get('sha256')
            novo |= mudou and nome != 'liberacao'  # a Liberação não entra na conta dos resultados
            BASES.mkdir(exist_ok=True); (BASES / f'{nome}.xlsx').write_bytes(b)
            arqs[nome] = dict(url=url, sha256=h, bytes=len(b), situacao='nova versão' if mudou else 'sem mudança')
        falta = [n for n in FINEP_ARQ if arqs.get(n, {}).get('situacao', 'falhou') == 'falhou']
        return dict(memoria, situacao='nova_versao' if novo else 'sem_mudanca', pagina=final, arquivos={**ant.get('arquivos', {}), **arqs},
                    detalhe='Não foi possível baixar: ' + ', '.join(falta) if falta else 'Planilhas verificadas',
                    reestimar=novo or ant.get('reestimar', False))
    return {**memoria, **fora}


def inpi(ant):
    """A BADEPI muda poucas vezes por ano; a lista de arquivos publicada denuncia a nova versão."""
    cod, html, _ = get(INPI_PAGINA)
    if cod != 200:
        return dict({k: ant[k] for k in ('sha256', 'n_arquivos', 'versao') if k in ant}, situacao='indisponivel', detalhe=f'Página da BADEPI respondeu {cod}')
    txt = html.decode('utf-8', 'ignore')
    links = sorted(set(re.findall(r'https://inpidrive\.inpi\.gov\.br/index\.php/s/\w+', txt)))
    if not links:  # página no ar, mas sem a lista: não confundir com versão nova
        return dict({k: ant[k] for k in ('sha256', 'n_arquivos', 'versao') if k in ant}, situacao='indisponivel', detalhe='Página da BADEPI no ar, mas sem a lista de arquivos')
    v = re.search(r'BADEPI\s+(\d+)', txt); versao = int(v[1]) if v else ant.get('versao')
    h = sha('|'.join(links).encode())
    mudou = bool(ant.get('sha256')) and h != ant.get('sha256')
    return dict(situacao='nova_versao' if mudou else 'sem_mudanca', sha256=h, n_arquivos=len(links), versao=versao,
                detalhe='Lista de arquivos da BADEPI mudou: conferir nova versão' if mudou else 'Mesma lista de arquivos da última verificação')


def num(v):
    try:
        return float(str(v).replace('.', '').replace(',', '.'))
    except ValueError:
        return 0.0


def tesouro_dia(d):
    cod, b, _ = get(TESOURO_URL.format(d.strftime('%Y%m%d')), timeout=600)
    if cod in (403, 404):  # o armazenamento do Portal responde 403 para dia ainda não publicado
        return None, 'sem arquivo ainda'
    if cod != 200 or not b:
        return None, f'falhou ({cod or b.decode(errors="ignore")})'
    return agrega_zip(b)


def agrega_zip(b):
    try:
        zf = zipfile.ZipFile(io.BytesIO(b))
    except zipfile.BadZipFile:
        return None, 'sem arquivo ainda'
    nome = next((n for n in zf.namelist() if n.endswith('_Despesas_Pagamento.csv')), None)
    if not nome:
        return None, 'sem arquivo de pagamentos'
    ag = dict(n=0, valor=0.0, n_finep=0, valor_finep=0.0)
    with zf.open(nome) as f:
        for row in csv.DictReader(io.TextIOWrapper(f, encoding='latin-1'), delimiter=';'):
            if row.get('Código Unidade Gestora') != UG:
                continue
            v = num(row.get('Valor do Pagamento Convertido pra R$', 0))
            ag['n'] += 1; ag['valor'] += v
            if 'FINANCIADORA DE ESTUDOS' in (row.get('Favorecido') or '').upper():
                ag['n_finep'] += 1; ag['valor_finep'] += v
    ag = {k: round(v, 2) for k, v in ag.items()}
    return ag, 'ok'


def tesouro(hist):
    """Processa os dias ainda não vistos (até 21 por execução), dos últimos 45 dias."""
    dias = hist.setdefault('tesouro_dias', {})
    feitos, falhas, sem = 0, 0, 0
    for i in range(45, 1, -1):
        d = HOJE - dt.timedelta(days=i)
        k = d.isoformat()
        if k in dias or feitos + falhas >= 21:
            continue
        ag, msg = tesouro_dia(d)
        if ag is not None:
            dias[k] = ag; feitos += 1
        elif msg == 'sem arquivo ainda':
            sem += 1
        else:
            falhas += 1
        time.sleep(3)  # o Portal bloqueia pedidos em paralelo
    ult = max(dias) if dias else None
    sit = 'indisponivel' if falhas and not feitos else ('atualizado' if feitos else 'sem_mudanca')
    return dict(situacao=sit, dias_novos=feitos, falhas=falhas, ultimo_dia=ult, dias_na_serie=len(dias),
                detalhe=f'{feitos} dia(s) novo(s) processado(s); {falhas} falha(s); {sem} dia(s) ainda sem arquivo')


def main():
    st, hist = le(ST, {}), le(HI, {'execucoes': []})
    agora = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3))).strftime('%Y-%m-%d %H:%M')
    novo = dict(verificado_em=agora, finep=finep(st.get('finep', {})), inpi=inpi(st.get('inpi', {})), tesouro=tesouro(hist))
    prox = HOJE + dt.timedelta(days=(7 - HOJE.weekday()) % 7 or 7)
    novo['proxima_verificacao'] = prox.isoformat()
    ST.write_text(json.dumps(novo, ensure_ascii=False, indent=1), encoding='utf-8')
    hist['execucoes'].append({'data': agora, **{f: novo[f]['situacao'] for f in ('finep', 'inpi', 'tesouro')}})
    hist['execucoes'] = hist['execucoes'][-104:]
    HI.write_text(json.dumps(hist, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({f: novo[f]['situacao'] for f in ('finep', 'inpi', 'tesouro')}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
