"""Confere se todo texto fixo do index.html tem tradução no en.js. Uso: python testes/testa_traducao.py"""
import json, pathlib, re
from html.parser import HTMLParser

RAIZ = pathlib.Path(__file__).resolve().parent.parent
h = (RAIZ / 'index.html').read_text(encoding='utf-8'); js = (RAIZ / 'en.js').read_text(encoding='utf-8')
bloco = js[js.index('{T: {') + 4:js.index('},\nP: [') + 1]; T = json.loads(bloco)


class Textos(HTMLParser):
    fora, falta = 0, []

    def ve(self, t):
        t = re.sub(r'\s+', ' ', t).strip()
        if re.search(r'[A-Za-zÀ-ú]{2}', t) and t not in T and t not in self.falta:
            self.falta.append(t)

    def handle_starttag(self, tag, attrs):
        self.fora += tag in ('pre', 'script')
        for k, v in attrs:
            if k in ('aria-label', 'title'):
                self.ve(v)

    def handle_endtag(self, tag):
        self.fora -= tag in ('pre', 'script')

    def handle_data(self, t):
        if not self.fora:
            self.ve(t)


p = Textos(); p.feed(h[h.index('<body>'):h.rindex('<script>')]); falta = [t for t in p.falta if t != 'English']
assert not falta, 'sem tradução no en.js: ' + ' | '.join(falta)
assert all(v.strip() for v in T.values())
print(f'tradução completa: {len(T)} trechos')