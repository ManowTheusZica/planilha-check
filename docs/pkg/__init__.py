"""planilha-check: valide CSV e XLSX por esquema, sem escrever codigo."""

from .esquema import Coluna, Esquema, carregar
from .leitores import ler, ler_csv, ler_xlsx
from .validacao import Erro, Resultado, validar

__version__ = "0.1.0"

__all__ = [
    "Coluna",
    "Esquema",
    "carregar",
    "ler",
    "ler_csv",
    "ler_xlsx",
    "Erro",
    "Resultado",
    "validar",
    "__version__",
]
