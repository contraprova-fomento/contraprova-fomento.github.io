"""Executa os cadernos de ensino do começo ao fim. Uso: python testes/roda_cadernos.py [pasta para salvar os executados]"""
import asyncio, pathlib, sys
import nbclient, nbformat
if sys.platform == 'win32':
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
E = pathlib.Path(__file__).resolve().parent.parent / 'ensino'
for p in sorted(E.glob('*.ipynb')):
    nb = nbformat.read(p, 4); nbformat.validate(nb); nbclient.NotebookClient(nb, timeout=600, kernel_name='python3', resources={'metadata': {'path': str(E)}}).execute(); print('ok', p.name)
    if len(sys.argv) > 1:
        nbformat.write(nb, pathlib.Path(sys.argv[1]) / p.name)