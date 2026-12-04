"""Relatorio em HTML e resumo em texto para o terminal."""

from __future__ import annotations

import datetime
import html
import os

CORES = {"ok": "#0f7b3f", "erro": "#b42318", "aviso": "#b54708", "texto": "#1d2433"}


def _escapar(valor):
    return html.escape("" if valor is None else str(valor))


def resumo_texto(resultado, limite=10):
    """Resumo curto para o terminal, com as primeiras ocorrencias."""
    linhas = []
    status = "APROVADO" if resultado.aprovado else "REPROVADO"
    linhas.append("%s — %d linha(s), %d erro(s) em %d linha(s) (%.1f%% ok)"
                  % (status, resultado.total_linhas, resultado.total_erros,
                     resultado.linhas_com_erro, resultado.taxa_ok))
    if resultado.colunas_faltando:
        linhas.append("Colunas faltando no arquivo: %s" % ", ".join(resultado.colunas_faltando))
    if resultado.colunas_extras:
        linhas.append("Colunas extras (ignoradas): %s" % ", ".join(resultado.colunas_extras))
    if resultado.erros:
        linhas.append("")
        for erro in resultado.erros[:limite]:
            linhas.append("  linha %d, coluna %s: %s  [%s]"
                          % (erro.linha, erro.coluna, erro.mensagem, erro.valor))
        restantes = len(resultado.erros) - limite
        if restantes > 0:
            linhas.append("  ... e mais %d erro(s)" % restantes)
    return "\n".join(linhas)


def gerar_html(resultado, caminho, titulo=None):
    """Escreve um relatorio HTML autocontido e devolve o caminho."""
    nome = titulo or ("Validacao de %s" % (resultado.tabela.aba or "arquivo"))
    total = resultado.total_linhas or 1
    percentual_erro = 100.0 * resultado.linhas_com_erro / total
    por_coluna = resultado.erros_por_coluna()
    maior = max([n for _, n in por_coluna], default=1) or 1

    barras = []
    for coluna, quantidade in por_coluna:
        largura = 100.0 * quantidade / maior
        barras.append(
            '<div class="barra"><span class="rotulo">%s</span>'
            '<span class="trilho"><span class="preenchido" style="width:%.1f%%"></span></span>'
            '<span class="numero">%d</span></div>'
            % (_escapar(coluna), largura, quantidade)
        )

    linhas_tabela = []
    for erro in resultado.erros[:2000]:
        linhas_tabela.append(
            "<tr><td class='num'>%d</td><td class='mono'>%s</td>"
            "<td class='mono'>%s</td><td>%s</td></tr>"
            % (erro.linha, _escapar(erro.coluna), _escapar(erro.valor), _escapar(erro.mensagem))
        )
    if not linhas_tabela:
        linhas_tabela.append(
            "<tr><td colspan='4' class='vazio'>Nenhum erro encontrado. "
            "O arquivo atende ao esquema.</td></tr>"
        )

    faltando = ""
    if resultado.colunas_faltando:
        faltando = ('<p class="alerta"><strong>Colunas faltando:</strong> %s</p>'
                    % _escapar(", ".join(resultado.colunas_faltando)))
    extras = ""
    if resultado.colunas_extras:
        extras = ('<p class="nota">Colunas extras ignoradas: %s</p>'
                  % _escapar(", ".join(resultado.colunas_extras)))

    cor_status = CORES["ok"] if resultado.aprovado else CORES["erro"]
    texto_status = "APROVADO" if resultado.aprovado else "%d ERRO%s" % (
        resultado.total_erros, "" if resultado.total_erros == 1 else "S"
    )

    documento = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{nome}</title>
<style>
  :root {{ --texto:#1d2433; --fraco:#667085; --linha:#e4e7ec; --fundo:#fbfbf9; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; padding:40px 24px; background:var(--fundo); color:var(--texto);
         font:15px/1.55 -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; }}
  .folha {{ max-width: 940px; margin: 0 auto; }}
  header {{ border-bottom:1px solid var(--linha); padding-bottom:18px; margin-bottom:26px; }}
  .selo {{ font:600 11px/1 ui-monospace, SFMono-Regular, Menlo, monospace; letter-spacing:.14em;
          text-transform:uppercase; color:{cor_status}; }}
  h1 {{ font-size:30px; line-height:1.15; margin:10px 0 6px; letter-spacing:-.02em; }}
  .meta {{ color:var(--fraco); font-size:13px; }}
  .cartoes {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:12px; margin:26px 0; }}
  .cartao {{ border:1px solid var(--linha); border-radius:10px; padding:14px 16px; background:#fff; }}
  .cartao .rotulo {{ font:600 10px/1 ui-monospace, Menlo, monospace; letter-spacing:.12em;
                    text-transform:uppercase; color:var(--fraco); }}
  .cartao .valor {{ font-size:28px; font-weight:650; letter-spacing:-.02em; margin-top:6px; }}
  .barra {{ display:flex; align-items:center; gap:10px; margin:6px 0; font-size:13px; }}
  .barra .rotulo {{ width:150px; font-family:ui-monospace, Menlo, monospace; font-size:12px; }}
  .barra .trilho {{ flex:1; height:6px; background:#eceff3; border-radius:3px; overflow:hidden; }}
  .barra .preenchido {{ display:block; height:100%; background:{cor_status}; }}
  .barra .numero {{ width:44px; text-align:right; font-variant-numeric:tabular-nums; color:var(--fraco); }}
  table {{ width:100%; border-collapse:collapse; margin-top:14px; background:#fff; font-size:13.5px; }}
  th {{ text-align:left; font:600 10px/1 ui-monospace, Menlo, monospace; letter-spacing:.1em;
       text-transform:uppercase; color:var(--fraco); padding:10px 12px; border-bottom:1px solid var(--linha); }}
  td {{ padding:9px 12px; border-bottom:1px solid #f1f2f4; vertical-align:top; }}
  td.num {{ text-align:right; font-variant-numeric:tabular-nums; color:var(--fraco); width:70px; }}
  td.mono {{ font-family:ui-monospace, Menlo, monospace; font-size:12.5px; }}
  .vazio {{ text-align:center; color:var(--fraco); padding:26px; }}
  .alerta {{ border-left:3px solid #b42318; background:#fef3f2; padding:10px 14px; border-radius:4px; }}
  .nota {{ color:var(--fraco); font-size:13px; }}
  footer {{ margin-top:30px; padding-top:14px; border-top:1px solid var(--linha);
            color:var(--fraco); font-size:12px; }}
  @media (max-width:560px) {{ .barra .rotulo {{ width:96px; }} h1 {{ font-size:24px; }} }}
</style>
</head>
<body>
<div class="folha">
  <header>
    <div class="selo">{texto_status}</div>
    <h1>{nome}</h1>
    <div class="meta">Gerado em {quando} · planilha-check</div>
  </header>

  <section class="cartoes">
    <div class="cartao"><div class="rotulo">linhas</div><div class="valor">{total_linhas}</div></div>
    <div class="cartao"><div class="rotulo">linhas ok</div><div class="valor">{linhas_ok}</div></div>
    <div class="cartao"><div class="rotulo">linhas com erro</div><div class="valor">{linhas_com_erro}</div></div>
    <div class="cartao"><div class="rotulo">erros</div><div class="valor">{total_erros}</div></div>
  </section>

  {faltando}
  {extras}

  <h2 style="font-size:15px;margin:28px 0 8px">Erros por coluna</h2>
  {barras}

  <h2 style="font-size:15px;margin:28px 0 4px">Ocorrencias</h2>
  <table>
    <thead><tr><th>Linha</th><th>Coluna</th><th>Valor</th><th>Problema</th></tr></thead>
    <tbody>{linhas_tabela}</tbody>
  </table>

  <footer>
    Relatorio gerado por planilha-check. Linhas com mais de um erro aparecem uma vez por erro.
    {truncado}
  </footer>
</div>
</body>
</html>
""".format(
        nome=_escapar(nome),
        cor_status=cor_status,
        texto_status=_escapar(texto_status),
        quando=datetime.datetime.now().strftime("%d/%m/%Y %H:%M"),
        total_linhas=resultado.total_linhas,
        linhas_ok=resultado.linhas_ok,
        linhas_com_erro=resultado.linhas_com_erro,
        total_erros=resultado.total_erros,
        faltando=faltando,
        extras=extras,
        barras="".join(barras) or '<p class="nota">Sem erros para agrupar.</p>',
        linhas_tabela="".join(linhas_tabela),
        truncado=("Mostrando os primeiros 2000 erros." if resultado.total_erros > 2000 else ""),
    )

    pasta = os.path.dirname(os.path.abspath(caminho))
    if pasta and not os.path.isdir(pasta):
        os.makedirs(pasta)
    with open(caminho, "w", encoding="utf-8") as arquivo:
        arquivo.write(documento)
    return caminho
