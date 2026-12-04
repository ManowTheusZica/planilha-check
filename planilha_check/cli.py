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
  planilha-check dados.xlsx --todas-abas --schema esquema.json
"""


def montar_parser():
    parser = argparse.ArgumentParser(
        prog="planilha-check",
        description=DESCRICAO,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("arquivo", help="caminho do .csv, .txt ou .xlsx")
    parser.add_argument("--schema", "-s", help="arquivo do esquema (.json ou .yaml)")
    parser.add_argument("--html", help="salvar relatorio HTML neste caminho")
    parser.add_argument("--json", dest="json_saida", help="salvar resultado em JSON neste caminho")
    parser.add_argument("--aba", help="nome da aba, quando o arquivo for .xlsx")
    parser.add_argument("--todas-abas", action="store_true",
                        help="validar todas as abas do .xlsx, uma secao por aba")
    parser.add_argument("--listar-abas", action="store_true",
                        help="mostrar as abas do .xlsx e sair")
    parser.add_argument("--max-erros", type=int, default=10,
                        help="quantas ocorrencias mostrar no terminal (padrao: 10)")
    parser.add_argument("--silencioso", "-q", action="store_true",
                        help="nao imprimir o resumo no terminal")
    parser.add_argument("--versao", action="version", version="planilha-check")
    return parser


def principal(argv=None):
    parser = montar_parser()
    args = parser.parse_args(argv)

    if args.listar_abas:
        try:
            for nome in leitores.listar_abas(args.arquivo):
                print(nome)
            return 0
        except leitores.ErroLeitura as erro:
            print("erro ao ler: %s" % erro, file=sys.stderr)
            return 2

    if not args.schema:
        parser.error("informe o esquema com --schema (ou use --listar-abas)")

    try:
        esquema = esquema_mod.carregar(args.schema)
    except esquema_mod.ErroEsquema as erro:
        print("erro no esquema: %s" % erro, file=sys.stderr)
        return 2

    try:
        lido = leitores.ler(args.arquivo, aba=args.aba, todas_abas=args.todas_abas)
    except leitores.ErroLeitura as erro:
        print("erro ao ler: %s" % erro, file=sys.stderr)
        return 2

    if isinstance(lido, list):
        resultados = [validacao.validar(tabela, esquema) for _, tabela in lido]
    else:
        resultados = [validacao.validar(lido, esquema)]

    if not args.silencioso:
        for resultado in resultados:
            if len(resultados) > 1:
                print("== %s ==" % (resultado.tabela.aba or "dados"))
            print(relatorio.resumo_texto(resultado, limite=max(1, args.max_erros)))
            print("")

        primeiro = resultados[0]
        origem = primeiro.tabela.codificacao or primeiro.tabela.aba or "xlsx"
        print("arquivo: %s (%s)" % (args.arquivo, origem))
        if primeiro.tabela.separador:
            print("separador detectado: %r" % primeiro.tabela.separador)
        if primeiro.esquema.regras:
            print("regras entre colunas: %d" % len(primeiro.esquema.regras))
        if len(resultados) > 1:
            print("abas validadas: %d" % len(resultados))

    if args.html:
        caminho = relatorio.gerar_html(resultados, args.html)
        if not args.silencioso:
            print("relatorio html: %s" % caminho)

    if args.json_saida:
        dados = [r.como_dicionario() for r in resultados]
        if len(dados) == 1:
            dados = dados[0]
        with open(args.json_saida, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo, ensure_ascii=False, indent=2)
        if not args.silencioso:
            print("resultado json: %s" % args.json_saida)

    return 0 if all(r.aprovado for r in resultados) else 1
