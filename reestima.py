"""Reestimação automática (GitHub Actions). Só roda quando a coleta encontra versão nova das planilhas da Finep.

1. lê as planilhas novas (pasta _bases, gravada pela coleta; se faltar, baixa de novo);
2. confere formato, tamanho e memória (a base não pode esquecer empresas que já tinha) e compara o CONTEÚDO com a última versão analisada (arquivo regravado sem mudança não conta);
3. baixa a BADEPI em vigor no INPI, refaz os 10 resultados e as 60 especificações, exatamente como no plano registrado;
4. acrescenta o resultado em reestimacoes.json, que o site lê sozinho. Só números agregados são gravados.
Se algo mudou de formato, nada é publicado: o motivo aparece no site e a pendência continua.
Uso: python reestima.py [--forcar]   (--forcar: uma pessoa conferiu a base; refaz a conta mesmo se empresas sumiram)
"""
import datetime as dt, hashlib, json, os, pathlib, re, sys, time, urllib.request
os.environ.setdefault('OMP_NUM_THREADS', '2')

AQUI = pathlib.Path(__file__).resolve().parent
BASES, SAIDA, ST, REF = AQUI / '_bases', AQUI / 'reestimacoes.json', AQUI / 'status.json', AQUI / 'referencia.json'
SENS = AQUI / 'sensibilidade_entrada.csv'  # fila da checagem HonestDiD (sensibilidade.R); some quando ela termina
ESQUECE = .01  # parte máxima das empresas da versão anterior que pode sumir sem conferência humana
UA = {'User-Agent': 'contraprova-fomento-coleta/1.0 (pesquisa academica; dados abertos)'}
INPI = 'https://www.gov.br/inpi/pt-br/inpi-data/dados-e-series-temporais/badepi'
ROT = dict(ptn=r'Patentes', prg=r'Programas? de Computador', mrc=r'Marcas', ctt=r'Contratos')


def baixa(url, destino, tent=4):
    for i in range(tent):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(destino, 'wb') as f:
                while b := r.read(1 << 20):
                    f.write(b)
                return r.headers.get('Content-Disposition') or ''
        except Exception:
            if i == tent - 1:
                raise
            time.sleep(20 * (i + 1))


def badepi():
    """Localiza os quatro .zip na página do INPI pelo título do link e confere se são todos da mesma versão."""
    baixa(INPI, BASES / 'inpi.html'); h = (BASES / 'inpi.html').read_text(encoding='utf-8', errors='ignore'); fontes, vs = {}, set()
    for k, nome in ROT.items():
        m = re.search(r'<a[^>]+href="(https://inpidrive[^"]+)"[^>]*>\s*' + nome + r'\s*</a>', h, re.I)
        if not m:
            raise ValueError(f'link da BADEPI não encontrado: {nome}')
        fontes[k] = str(BASES / f'{k}.zip'); cd = baixa(m[1].rstrip('/') + '/download', fontes[k])
        v = re.search(r'badepiv(\d+)_' + k, cd)
        if not v:
            raise ValueError(f'arquivo inesperado do INPI: {cd[:80]}')
        vs.add(int(v[1]))
    if len(vs) != 1:
        raise ValueError(f'versões diferentes da BADEPI entre as bases: {sorted(vs)}')
    return fontes, vs.pop()


def resumo(ap, na):
    """Impressão digital do conteúdo que entra na conta, número de linhas e contagem de empresas."""
    from contraprova.dados import contagem
    h = hashlib.sha256()
    for d in (ap, na):
        h.update('\n'.join(sorted(d.astype(str).agg('|'.join, axis=1))).encode())
    return dict(conteudo=h.hexdigest(), aprovadas=len(ap), rejeitadas=len(na), contagem=contagem(ap, na))


def posicao(xlsx):
    """Data de posição escrita no cabeçalho da planilha (a mais antiga entre as abas de projetos), ou None se não achar."""
    import openpyxl
    wb = openpyxl.load_workbook(xlsx, read_only=True); ds = []
    for a in wb.sheetnames:
        if a in ('Projetos_Subvenção_Direta', 'Projetos_Crédito_Direto', 'Projetos Não Aprovados'):
            for lin in wb[a].iter_rows(max_row=12, values_only=True):
                ds += [dt.datetime.strptime(m[1], '%d/%m/%Y').date().isoformat() for c in lin if isinstance(c, str) and (m := re.match(r'Posição: (\d{2}/\d{2}/\d{4})', c.strip()))]
    wb.close()
    return min(ds) if ds else None


def main(forcar=False, fontes=None, versao=None, reps=999):
    from contraprova.avalia import avalia
    from contraprova.dados import FormatoMudou, fim, le_finep, le_inpi, sumiu
    st = json.loads(ST.read_text(encoding='utf-8')); F = st.get('finep', {})
    if not (F.get('reestimar') or forcar):
        print('nada a reestimar'); return 0
    BASES.mkdir(exist_ok=True); hoje = dt.datetime.now(dt.timezone(dt.timedelta(hours=-3)))
    hist = json.loads(SAIDA.read_text(encoding='utf-8')) if SAIDA.exists() else []
    ref = hist[-1]['base'] if hist else json.loads(REF.read_text(encoding='utf-8'))
    try:
        for n in ('contratacao', 'nao_aprovados'):
            if not (BASES / f'{n}.xlsx').exists():
                baixa(F['arquivos'][n]['url'], BASES / f'{n}.xlsx')
        ap, na = le_finep(BASES / 'contratacao.xlsx', BASES / 'nao_aprovados.xlsx', hoje.year); base = resumo(ap, na)
        for q in ('aprovadas', 'rejeitadas'):
            if base[q] < .9 * ref[q]:
                raise FormatoMudou(f'a planilha de {q} encolheu de {ref[q]} para {base[q]} linhas')
        perda = sumiu(ref.get('contagem', {}), base['contagem'])
        if perda > ESQUECE and not forcar:
            raise FormatoMudou(f'{100 * perda:.1f}% das empresas da versão anterior sumiram da planilha nova; aguarda conferência humana'.replace('.', ',', 1))
        if base['conteudo'] == ref['conteudo']:
            F.update(reestimar=False, reestimacao='Arquivo novo, mas com o mesmo conteúdo usado na conta: resultados mantidos')
        else:
            if fontes is None:
                fontes, versao = badepi()
            ev = le_inpi(fontes, set(ap.c8) | set(na.c8)); u = fim(versao)['mrc']
            por = lambda a: sum(t == a for _, t in ev['mrc'])
            if por(u) < .5 * por(u - 1):
                raise FormatoMudou(f'a BADEPI {versao} parece incompleta em {u}')
            r = avalia(ap, na, ev, versao, reps=reps)
            sens = r.pop('sensibilidade_entrada'); quando = hoje.strftime('%Y-%m-%d %H:%M')
            hist.append(dict(feito_em=quando, tipo='confirmatório', posicoes={n: posicao(BASES / f'{n}.xlsx') for n in ('contratacao', 'nao_aprovados')}, base=base, **r))
            SAIDA.write_text(json.dumps(hist[-60:], ensure_ascii=False, indent=1), encoding='utf-8')
            SENS.write_text('versao,desfecho,instr,k,beta,kj,cov\n' + ''.join(f'{quando},' + ','.join(map(str, l)) + '\n' for l in sens), encoding='utf-8')
            F.update(reestimar=False, reestimacao=f'Resultados refeitos em {hoje:%d/%m/%Y} com a BADEPI {versao}')
        cod = 0
    except Exception as e:
        F['reestimacao'] = f'Reestimação suspensa: {e if isinstance(e, (FormatoMudou, ValueError)) else type(e).__name__}'; cod = 1
    st['finep'] = F; ST.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding='utf-8'); print(F['reestimacao'])
    return cod


if __name__ == '__main__':
    sys.exit(main('--forcar' in sys.argv))