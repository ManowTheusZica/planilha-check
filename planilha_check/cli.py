"""Linha de comando do planilha-check."""

from __future__ import annotations

import argparse
import json
import sys

from . import esquema as esquema_mod
from . import comparador, detector, leitores, relatorio, validacao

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
    parser.add_argument("--sugerir-esquema", action="store_true",
                        help="olhar o arquivo e imprimir um esquema sugerido (JSON)")
    parser.add_argument("--saida-esquema", dest="saida_esquema",
                        help="salvar o esquema sugerido neste arquivo")
    parser.add_argument("--comparar", metavar="ARQUIVO_ANTIGO",
                        help="comparar o arquivo com uma versao anterior")
    parser.add_argument("--chave", help="coluna que identifica a linha na comparacao")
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

    if not args.schema and not (args.sugerir_esquema or args.comparar):
        parser.error("informe o esquema com --schema "
                     "(ou use --listar-abas, --sugerir-esquema, --comparar)")

    esquema = None
    if args.schema:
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

    if args.sugerir_esquema:
        tabela = lido[0][1] if isinstance(lido, list) else lido
        sugerido, detalhes = detector.sugerir_esquema(tabela)
        texto = json.dumps(sugerido, ensure_ascii=False, indent=2)
        if args.saida_esquema:
            with open(args.saida_esquema, "w", encoding="utf-8") as arquivo:
                arquivo.write(texto + "\n")
            if not args.silencioso:
                print("esquema sugerido salvo em: %s" % args.saida_esquema)
        if not args.silencioso:
            print(texto)
            print("")
            print("confianca por coluna:")
            print(detector.relatorio_sugestao(detalhes))
        return 0

    if args.comparar:
        try:
            antiga = leitores.ler(args.comparar, aba=args.aba)
        except leitores.ErroLeitura as erro:
            print("erro ao ler a versao antiga: %s" % erro, file=sys.stderr)
            return 2
        nova = lido[0][1] if isinstance(lido, list) else lido
        try:
            resultado_diff = comparador.comparar(antiga, nova, args.chave)
        except ValueError as erro:
            print("erro na comparacao: %s" % erro, file=sys.stderr)
            return 2
        if not args.silencioso:
            print(comparador.resumo_texto(resultado_diff, limite=max(1, args.max_erros)))
        if args.html:
            caminho = relatorio.gerar_html_comparacao(resultado_diff, args.html)
            if not args.silencioso:
                print("relatorio html: %s" % caminho)
        if args.json_saida:
            with open(args.json_saida, "w", encoding="utf-8") as arquivo:
                json.dump(resultado_diff, arquivo, ensure_ascii=False, indent=2)
            if not args.silencioso:
                print("resultado json: %s" % args.json_saida)
        return 0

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
