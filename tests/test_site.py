# -*- coding: utf-8 -*-
"""O site carrega copias dos modulos em docs/pkg; elas precisam ser identicas."""

import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIGEM = os.path.join(RAIZ, "planilha_check")
DESTINO = os.path.join(RAIZ, "docs", "pkg")

MODULOS = ["__init__.py", "valores.py", "esquema.py", "leitores.py", "validacao.py",
           "relatorio.py", "detector.py", "comparador.py"]


def test_copias_do_site_estao_sincronizadas():
    divergentes = []
    for nome in MODULOS:
        with open(os.path.join(ORIGEM, nome), encoding="utf-8") as arquivo:
            original = arquivo.read()
        caminho_copia = os.path.join(DESTINO, nome)
        if not os.path.exists(caminho_copia):
            divergentes.append(nome + " (ausente)")
            continue
        with open(caminho_copia, encoding="utf-8") as arquivo:
            copia = arquivo.read()
        if copia != original:
            divergentes.append(nome)
    assert not divergentes, (
        "docs/pkg desatualizado: %s. rode python scripts/sincronizar_docs.py" % ", ".join(divergentes)
    )


def test_site_tem_os_arquivos_minimos():
    for nome in ("index.html", "app.js", "estilo.css", "referencia.html", ".nojekyll"):
        assert os.path.exists(os.path.join(RAIZ, "docs", nome)), "falta docs/" + nome
