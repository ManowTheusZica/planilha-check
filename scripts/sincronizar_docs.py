"""Copia os modulos para docs/pkg, que e' o que o site carrega no navegador."""
import os
import shutil

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGEM = os.path.join(RAIZ, "planilha_check")
DESTINO = os.path.join(RAIZ, "docs", "pkg")

MODULOS = ["__init__.py", "valores.py", "esquema.py", "leitores.py", "validacao.py",
           "relatorio.py", "detector.py", "comparador.py"]

os.makedirs(DESTINO, exist_ok=True)
for nome in MODULOS:
    shutil.copyfile(os.path.join(ORIGEM, nome), os.path.join(DESTINO, nome))
print("docs/pkg sincronizado: %d arquivos" % len(MODULOS))
