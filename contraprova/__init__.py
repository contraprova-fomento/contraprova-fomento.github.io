"""Contraprova: avaliação aberta do fomento à inovação, com leitura honesta de resultados inconclusivos."""
from .estimador import estima, pesos
from .leitura import bh, classe, holm, mde, placebo_aprovado, vezes_mais_dados
from .simula import simula

__version__ = "0.1.0"