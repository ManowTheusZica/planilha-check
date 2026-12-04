"""Linha de comando do planilha-check."""

from __future__ import annotations

import argparse
import json
import sys

from . import esquema as esquema_mod
from . import leitores, relatorio, validacao

DESCRICAO = """Valida CSV ou XLSX contra um esquema e explica cada problema em portugues.

Exemplo:
  planilha-check clientes.csv --schema esquema.json --html relatorio.html
"""


def montar_parser():
    parser = argparse.ArgumentParser(
        prog="planilha-check",
        description=DESCRICAO,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("arquivo", help="caminho do .csv, .txt ou .xlsx")
    parser.add_argument("--schema", "-s", required=True, help="arquivo do esquema (.json ou .yaml)")
    parser.add_argument("--html", help="salvar relatorio HTML neste caminho")
    parser.add_argument("--json", dest="json_saida", help="salvar resultado em JSON neste caminho")
    parser.add_argument("--aba", help="nome da aba, quando o arquivo for .xlsx")
    parser.add_argument("--max-erros", type=int, default=10,
                        help="quantas ocorrencias mostrar no terminal (padrao: 10)")
    parser.add_argument("--silencioso", "-q", action="store_true",
                        help="nao imprimir o resumo no terminal")
    parser.add_argument("--versao", action="version", version="planilha-check")
    return parser


def principal(argv=None):
    parser = montar_parser()
    args = parser.parse_args(argv)

    try:
        esquema = esquema_mod.carregar(args.schema)
    except esquema_mod.ErroEsquema as erro:
        print("erro no esquema: %s" % erro, file=sys.stderr)
        return 2

    try:
        tabela = leitores.ler(args.arquivo, aba=args.aba)
    except leitores.ErroLeitura as erro:
        print("erro ao ler: %s" % erro, file=sys.stderr)
        return 2

    resultado = validacao.validar(tabela, esquema)

    if not args.silencioso:
        print(relatorio.resumo_texto(resultado, limite=max(1, args.max_erros)))
        print("")
        print("arquivo: %s (%s)" % (args.arquivo, tabela.codificacao or tabela.aba or "xlsx"))
        if tabela.separador:
            print("separador detectado: %r" % tabela.separador)

    if args.html:
        caminho = relatorio.gerar_html(resultado, args.html)
        if not args.silencioso:
            print("relatorio html: %s" % caminho)

    if args.json_saida:
        with open(args.json_saida, "w", encoding="utf-8") as arquivo:
            json.dump(resultado.como_dicionario(), arquivo, ensure_ascii=False, indent=2)
        if not args.silencioso:
            print("resultado json: %s" % args.json_saida)

    return 0 if resultado.aprovado else 1
