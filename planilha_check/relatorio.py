"""Relatorio em texto e HTML (autocontido, sem dependencia externa)."""

from __future__ import annotations

import datetime
import html


def _escapar(valor):
    return html.escape("" if valor is None else str(valor), quote=True)


def _plural(quantidade, singular, plural):
    """1 linha / 2 linhas — sem 'linha(s)'."""
    return "%d %s" % (quantidade, singular if quantidade == 1 else plural)


def resumo_texto(resultado, limite=10):
    """Resumo curto para o terminal."""
    linhas = []
    if resultado.colunas_faltando:
        linhas.append("colunas que faltam no arquivo: %s" % ", ".join(resultado.colunas_faltando))
    if resultado.total_erros == 0 and not resultado.colunas_faltando:
        linhas.append("APROVADO — %s, nenhum problema encontrado." % _plural(resultado.total_linhas, "linha", "linhas"))
        return "\n".join(linhas)

    linhas.append(
        "REPROVADO — %s, %s em %s (%.1f%% ok)"
        % (_plural(resultado.total_linhas, "linha", "linhas"),
           _plural(resultado.total_erros, "erro", "erros"),
           _plural(resultado.linhas_com_erro, "linha", "linhas"),
           resultado.taxa_ok)
    )
    for erro in resultado.erros[:limite]:
        linhas.append(
            "  linha %d, coluna %s: %s%s"
            % (erro.linha, erro.coluna, erro.mensagem,
               " (valor: %r)" % erro.valor if str(erro.valor).strip() else "")
        )
    if resultado.total_erros > limite:
        linhas.append("  ... e mais %d erro(s)" % (resultado.total_erros - limite))
    return "\n".join(linhas)


def _cartoes(resultado):
    itens = [
        ("linhas", resultado.total_linhas),
        ("linhas ok", resultado.linhas_ok),
        ("com erro", resultado.linhas_com_erro),
        ("erros", resultado.total_erros),
        ("taxa ok", "%.1f%%" % resultado.taxa_ok),
    ]
    return "".join(
        '<div class="cartao"><div class="rotulo">%s</div><div class="valor">%s</div></div>'
        % (_escapar(rotulo), _escapar(valor))
        for rotulo, valor in itens
    )


def _barras(resultado):
    por_coluna = resultado.erros_por_coluna()
    if not por_coluna:
        return ""
    maior = max(n for _, n in por_coluna) or 1
    linhas = []
    for coluna, quantidade in por_coluna:
        largura = 100.0 * quantidade / maior
        linhas.append(
            '<div class="barra"><span class="nome">%s</span>'
            '<span class="trilho"><span class="cheio" style="width:%.1f%%"></span></span>'
            '<span class="num">%d</span></div>'
            % (_escapar(coluna), largura, quantidade)
        )
    return '<div class="barras">%s</div>' % "".join(linhas)


def _tabela(resultado):
    if not resultado.erros:
        return '<p class="vazio">Nenhum problema encontrado.</p>'
    linhas = []
    anterior = None
    for erro in resultado.erros:
        repetida = " repetida" if erro.linha == anterior else ""
        anterior = erro.linha
        valor = str(erro.valor)
        celula = ('<span class="vazio-cel">(vazio)</span>' if valor == ""
                  else _escapar(valor))
        linhas.append(
            '<tr><td class="n%s">%d</td><td class="m">%s</td><td class="m">%s</td>'
            '<td>%s</td></tr>'
            % (repetida, erro.linha, _escapar(erro.coluna), celula, _escapar(erro.mensagem))
        )
    return (
        '<table><thead><tr><th>Linha</th><th>Coluna</th><th>Valor</th>'
        '<th>Problema</th></tr></thead><tbody>%s</tbody></table>' % "".join(linhas)
    )


ESTILO = """
  :root{ --papel:#f8f6f0; --tinta:#15171b; --fraco:#6f7480; --linha:#e2ded3;
         --verde:#11603c; --barro:#a83f22; }
  *{box-sizing:border-box}
  body{margin:0;background:var(--papel);color:var(--tinta);
    font:15px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
    -webkit-font-smoothing:antialiased}
  .folha{max-width:960px;margin:0 auto;padding:40px 24px 60px}
  h1{font-size:30px;letter-spacing:-.02em;margin:0 0 6px}
  h2{font-size:19px;letter-spacing:-.01em;margin:34px 0 10px}
  .sub{color:var(--fraco);font-size:13.5px;margin:0 0 22px}
  .selo{display:inline-block;font:11px/1 ui-monospace,Menlo,monospace;letter-spacing:.1em;
    text-transform:uppercase;padding:6px 10px;border-radius:999px;margin-bottom:14px}
  .selo.ok{background:#e7f1ea;color:var(--verde)}
  .selo.ruim{background:#fbeee9;color:var(--barro)}
  .cartoes{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));
    gap:10px;margin:18px 0 24px}
  .cartao{border:1px solid var(--linha);border-radius:10px;padding:12px 14px;background:#fdfcf8}
  .cartao .rotulo{font:10px/1.4 ui-monospace,Menlo,monospace;letter-spacing:.12em;
    text-transform:uppercase;color:var(--fraco)}
  .cartao .valor{font-size:24px;letter-spacing:-.02em;margin-top:2px;font-variant-numeric:tabular-nums}
  .barras{margin:0 0 22px}
  .barra{display:grid;grid-template-columns:150px 1fr 42px;gap:10px;align-items:center;
    padding:3px 0;font-size:13px}
  .barra .nome{font:11.5px ui-monospace,Menlo,monospace;color:#3d424b;overflow:hidden;
    text-overflow:ellipsis}
  .barra .trilho{height:7px;background:#eceae4;border-radius:4px;overflow:hidden}
  .barra .cheio{display:block;height:100%;background:var(--barro);border-radius:4px}
  .barra .num{text-align:right;color:var(--fraco);font-variant-numeric:tabular-nums}
  table{width:100%;border-collapse:collapse;font-size:13px;background:#fdfcf8;
    border:1px solid var(--linha);border-radius:10px;overflow:hidden}
  th{text-align:left;font:9.5px/1.4 ui-monospace,Menlo,monospace;letter-spacing:.13em;
    text-transform:uppercase;color:var(--fraco);padding:10px 12px;border-bottom:1px solid var(--linha);
    background:#f8f6f0}
  td{padding:8px 12px;border-bottom:1px solid #f0ede4;vertical-align:top}
  tr:last-child td{border-bottom:0}
  td.n{text-align:right;color:var(--fraco);width:62px;font-variant-numeric:tabular-nums}
  td.n.repetida{color:#cfc9ba}
  td.m{font:12px ui-monospace,Menlo,monospace}
  .vazio-cel{color:var(--fraco);font-style:italic}
  .vazio{padding:18px;border:1px dashed var(--linha);border-radius:10px;color:var(--fraco)}
  .falta{background:#fbeee9;border:1px solid #e7c3b6;border-radius:10px;padding:12px 14px;
    font-size:13.5px;margin-bottom:18px}
  .aviso{background:#fdf6e7;border:1px solid #ecd9ac;border-radius:10px;padding:12px 14px;
    font-size:13.5px;margin-bottom:18px}
  footer{margin-top:36px;padding-top:16px;border-top:1px solid var(--linha);
    color:var(--fraco);font-size:12px}
  @media(max-width:560px){.barra{grid-template-columns:104px 1fr 34px}
    body{font-size:14px}.folha{padding:26px 16px 40px}}
"""


def _secao(resultado, titulo):
    partes = ['<h2>%s</h2>' % _escapar(titulo)]
    partes.append('<div class="sub">%s · %s</div>' % (
        _escapar(resultado.tabela.codificacao or "xlsx"),
        _plural(resultado.total_linhas, "linha", "linhas")))
    if resultado.colunas_faltando:
        partes.append('<div class="falta">Colunas que o esquema espera e o arquivo não tem: <b>%s</b></div>'
                      % _escapar(", ".join(resultado.colunas_faltando)))
    if resultado.colunas_extras and not resultado.esquema.permitir_extras:
        partes.append('<div class="aviso">Colunas fora do esquema: <b>%s</b></div>'
                      % _escapar(", ".join(resultado.colunas_extras)))
    partes.append('<div class="cartoes">%s</div>' % _cartoes(resultado))
    partes.append(_barras(resultado))
    partes.append(_tabela(resultado))
    return "".join(partes)


def gerar_html_comparacao(resultado, caminho, titulo=None):
    """Relatorio HTML de comparacao entre duas versoes da planilha."""
    nome = titulo or "comparação de planilhas"
    chave = resultado.get("coluna_chave")
    partes = [
        '<div class="selo %s">%s</div>' % (
            "ok" if not resultado["mudancas"] else "ruim",
            "SEM MUDANÇAS" if not resultado["mudancas"]
            else _plural(len(resultado["mudancas"]), "MUDANÇA", "MUDANÇAS").upper()),
        "<h1>%s</h1>" % _escapar(nome),
        '<p class="sub">%s antes · %s depois%s · gerado em %s</p>' % (
            _plural(resultado["linhas_antigas"], "linha", "linhas"),
            _plural(resultado["linhas_novas"], "linha", "linhas"),
            " · chave: %s" % _escapar(chave) if chave else " · comparação por posição",
            datetime.datetime.now().strftime("%d/%m/%Y às %H:%M")),
        '<div class="cartoes">'
        '<div class="cartao"><div class="rotulo">adicionadas</div><div class="valor">%d</div></div>'
        '<div class="cartao"><div class="rotulo">removidas</div><div class="valor">%d</div></div>'
        '<div class="cartao"><div class="rotulo">alteradas</div><div class="valor">%d</div></div>'
        "</div>" % (resultado["adicionadas"], resultado["removidas"], resultado["alteradas"]),
    ]
    if resultado["colunas_so_na_antiga"]:
        partes.append('<div class="falta">Colunas que existiam antes e sumiram: <b>%s</b></div>'
                      % _escapar(", ".join(resultado["colunas_so_na_antiga"])))
    if resultado["colunas_so_na_nova"]:
        partes.append('<div class="aviso">Colunas novas: <b>%s</b></div>'
                      % _escapar(", ".join(resultado["colunas_so_na_nova"])))

    if resultado["mudancas"]:
        linhas = []
        for mudanca in resultado["mudancas"]:
            if mudanca["tipo"] == "adicionada":
                linhas.append(
                    '<tr><td class="m">+</td><td class="n">%d</td><td class="m">%s</td>'
                    "<td colspan=\"2\">linha nova</td></tr>"
                    % (mudanca["linha"] or 0, _escapar(mudanca["chave"])))
            elif mudanca["tipo"] == "removida":
                linhas.append(
                    '<tr><td class="m">−</td><td class="n">%d</td><td class="m">%s</td>'
                    "<td colspan=\"2\">linha removida</td></tr>"
                    % (mudanca["linha"] or 0, _escapar(mudanca["chave"])))
            else:
                linhas.append(
                    '<tr><td class="m">~</td><td class="n">%d</td><td class="m">%s</td>'
                    '<td class="m">%s</td><td><s>%s</s> → <b>%s</b></td></tr>'
                    % (mudanca["linha"] or 0, _escapar(mudanca["chave"]),
                       _escapar(mudanca["coluna"]), _escapar(mudanca["antes"]),
                       _escapar(mudanca["depois"])))
        partes.append(
            "<table><thead><tr><th></th><th>Linha</th><th>Chave</th><th>Coluna</th>"
            "<th>Antes → depois</th></tr></thead><tbody>%s</tbody></table>"
            % "".join(linhas))
    else:
        partes.append('<p class="vazio">As duas versões são idênticas nas colunas em comum.</p>')

    partes.append("<footer>Gerado por planilha-check · comparação de versões</footer>")
    documento = (
        "<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Comparação — %s</title><style>%s</style></head><body>"
        "<div class=\"folha\">%s</div></body></html>"
        % (_escapar(nome), ESTILO, "".join(partes))
    )
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(documento)
    return caminho


def gerar_html(resultados, caminho, titulo=None):
    """Escreve o relatorio HTML e devolve o caminho.

    Aceita um Resultado ou uma lista deles (uma secao por aba/arquivo).
    """
    if not isinstance(resultados, (list, tuple)):
        resultados = [resultados]
    resultados = list(resultados)
    if not resultados:
        raise ValueError("nenhum resultado para relatar")

    total_erros = sum(r.total_erros for r in resultados)
    aprovado = all(r.aprovado for r in resultados)
    nome = titulo or resultados[0].esquema.nome or "arquivo"

    partes = [
        '<div class="selo %s">%s</div>' % ("ok" if aprovado else "ruim",
                                           "APROVADO" if aprovado else "REPROVADO"),
        "<h1>%s</h1>" % _escapar(nome),
        '<p class="sub">%d seção(ões) · %d erro(s) no total · gerado em %s</p>'
        % (len(resultados), total_erros,
           datetime.datetime.now().strftime("%d/%m/%Y às %H:%M")),
    ]
    for resultado in resultados:
        rotulo = resultado.tabela.aba or "dados"
        partes.append(_secao(resultado, rotulo))

    partes.append(
        "<footer>Gerado por planilha-check · regras: %d coluna(s), %d regra(s) entre colunas</footer>"
        % (len(resultados[0].esquema.colunas), len(resultados[0].esquema.regras))
    )

    documento = (
        "<!DOCTYPE html><html lang=\"pt-BR\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>Relatório — %s</title><style>%s</style></head><body>"
        "<div class=\"folha\">%s</div></body></html>"
        % (_escapar(nome), ESTILO, "".join(partes))
    )
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(documento)
    return caminho
