"""Compara duas versoes da mesma planilha: o que entrou, saiu e mudou.

Serve para o caso classico: voce recebeu a base revisada e precisa saber o que
mexeram, sem abrir as duas lado a lado e envelhecer no processo.
"""

from __future__ import annotations

from . import valores

TIPO_ADICIONADA = "adicionada"
TIPO_REMOVIDA = "removida"
TIPO_ALTERADA = "alterada"


class Mudanca(object):
    def __init__(self, tipo, chave, coluna=None, antes=None, depois=None, linha=None):
        self.tipo = tipo
        self.chave = chave
        self.coluna = coluna
        self.antes = antes
        self.depois = depois
        self.linha = linha

    def como_dicionario(self):
        return {
            "tipo": self.tipo,
            "chave": self.chave,
            "coluna": self.coluna,
            "antes": self.antes,
            "depois": self.depois,
            "linha": self.linha,
        }


def _chave_da_linha(linha, indice):
    if indice is None or indice >= len(linha):
        return None
    return valores.limpar_texto(linha[indice])


def _normalizar(valor):
    return valores.sem_acento(str(valor)).strip().lower()


def comparar(antiga, nova, coluna_chave=None):
    """Compara duas Tabelas. Devolve um dicionario com as mudancas.

    Com coluna_chave, casa as linhas pela chave (CPF, codigo, pedido).
    Sem chave, casa pela posicao da linha.
    """
    if coluna_chave and coluna_chave not in antiga.cabecalho:
        raise ValueError("coluna chave '%s' nao existe na planilha antiga" % coluna_chave)
    if coluna_chave and coluna_chave not in nova.cabecalho:
        raise ValueError("coluna chave '%s' nao existe na planilha nova" % coluna_chave)

    indice_antiga = antiga.cabecalho.index(coluna_chave) if coluna_chave else None
    indice_nova = nova.cabecalho.index(coluna_chave) if coluna_chave else None

    colunas = [c for c in antiga.cabecalho if c in nova.cabecalho]
    colunas_so_antiga = [c for c in antiga.cabecalho if c not in nova.cabecalho]
    colunas_so_nova = [c for c in nova.cabecalho if c not in antiga.cabecalho]

    por_chave_antiga = {}
    for numero, linha in enumerate(antiga.linhas, start=2):
        chave = _chave_da_linha(linha, indice_antiga)
        if chave is None:
            chave = "#%d" % numero
        while chave in por_chave_antiga:
            chave = chave + " (duplicada %d)" % numero
        por_chave_antiga[chave] = (numero, linha)

    por_chave_nova = {}
    for numero, linha in enumerate(nova.linhas, start=2):
        chave = _chave_da_linha(linha, indice_nova)
        if chave is None:
            chave = "#%d" % numero
        while chave in por_chave_nova:
            chave = chave + " (duplicada %d)" % numero
        por_chave_nova[chave] = (numero, linha)

    mudancas = []

    for chave, (numero, linha) in por_chave_nova.items():
        if chave not in por_chave_antiga:
            mudancas.append(Mudanca(TIPO_ADICIONADA, chave, linha=numero))
            continue
        numero_antigo, linha_antiga = por_chave_antiga[chave]
        for nome in colunas:
            antes = linha_antiga[antiga.cabecalho.index(nome)]
            depois = linha[nova.cabecalho.index(nome)]
            if _normalizar(antes) != _normalizar(depois):
                mudancas.append(Mudanca(
                    TIPO_ALTERADA, chave, coluna=nome,
                    antes=str(antes), depois=str(depois), linha=numero,
                ))

    for chave, (numero, linha) in por_chave_antiga.items():
        if chave not in por_chave_nova:
            mudancas.append(Mudanca(TIPO_REMOVIDA, chave, linha=numero))

    contagem = {TIPO_ADICIONADA: 0, TIPO_REMOVIDA: 0, TIPO_ALTERADA: 0}
    for mudanca in mudancas:
        contagem[mudanca.tipo] += 1

    return {
        "coluna_chave": coluna_chave,
        "linhas_antigas": len(antiga),
        "linhas_novas": len(nova),
        "adicionadas": contagem[TIPO_ADICIONADA],
        "removidas": contagem[TIPO_REMOVIDA],
        "alteradas": contagem[TIPO_ALTERADA],
        "colunas_so_na_antiga": colunas_so_antiga,
        "colunas_so_na_nova": colunas_so_nova,
        "mudancas": [m.como_dicionario() for m in mudancas],
    }


def _s(quantidade, singular, plural):
    return singular if quantidade == 1 else plural


def resumo_texto(resultado, limite=20):
    linhas = [
        "comparacao: %d %s antes, %d depois"
        % (resultado["linhas_antigas"],
           "linha" if resultado["linhas_antigas"] == 1 else "linhas",
           resultado["linhas_novas"]),
        "  + %d %s   - %d %s   ~ %d %s"
        % (resultado["adicionadas"], _s(resultado["adicionadas"], "adicionada", "adicionadas"),
           resultado["removidas"], _s(resultado["removidas"], "removida", "removidas"),
           resultado["alteradas"], _s(resultado["alteradas"], "alterada", "alteradas")),
    ]
    if resultado["colunas_so_na_antiga"]:
        linhas.append("  colunas que sumiram: %s"
                      % ", ".join(resultado["colunas_so_na_antiga"]))
    if resultado["colunas_so_na_nova"]:
        linhas.append("  colunas novas: %s" % ", ".join(resultado["colunas_so_na_nova"]))

    mostradas = 0
    for mudanca in resultado["mudancas"]:
        if mostradas >= limite:
            linhas.append("  ... e mais %d %s" % (len(resultado["mudancas"]) - limite,
                                              "mudanca" if len(resultado["mudancas"]) - limite == 1 else "mudancas"))
            break
        if mudanca["tipo"] == TIPO_ADICIONADA:
            linhas.append("  + linha %d (%s)" % (mudanca["linha"], mudanca["chave"]))
        elif mudanca["tipo"] == TIPO_REMOVIDA:
            linhas.append("  - linha %d (%s)" % (mudanca["linha"], mudanca["chave"]))
        else:
            linhas.append("  ~ linha %d, %s: %r -> %r"
                          % (mudanca["linha"], mudanca["coluna"],
                             mudanca["antes"], mudanca["depois"]))
        mostradas += 1
    return "\n".join(linhas)
