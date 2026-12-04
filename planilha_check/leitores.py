"""Leitura de CSV e XLSX com deteccao de codificacao e separador.

O objetivo e' abrir o arquivo que a pessoa tem na mao, sem pedir que ela
converta nada: CSV em latin-1 do Excel antigo, separado por ponto e virgula,
com BOM de utf-8, ou uma aba de .xlsx.
"""

from __future__ import annotations

import csv
import io
import os

CODIFICACOES = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
SEPARADORES = (";", ",", "\t", "|")


class ErroLeitura(Exception):
    """Nao foi possivel ler o arquivo."""


class Tabela(object):
    """Cabecalho e linhas lidas do arquivo."""

    def __init__(self, cabecalho, linhas, codificacao=None, separador=None, aba=None):
        self.cabecalho = cabecalho
        self.linhas = linhas
        self.codificacao = codificacao
        self.separador = separador
        self.aba = aba

    def __len__(self):
        return len(self.linhas)


def _decodificar(bruto):
    for codificacao in CODIFICACOES:
        try:
            return bruto.decode(codificacao), codificacao
        except UnicodeDecodeError:
            continue
    return bruto.decode("latin-1", errors="replace"), "latin-1"


def _detectar_separador(amostra):
    try:
        dialeto = csv.Sniffer().sniff(amostra, delimiters="".join(SEPARADORES))
        return dialeto.delimiter
    except csv.Error:
        pass
    # fallback: o separador que aparece mais vezes na primeira linha
    primeira = amostra.splitlines()[0] if amostra else ""
    contagem = [(primeira.count(s), s) for s in SEPARADORES]
    contagem.sort(reverse=True)
    return contagem[0][1]


def ler_csv(caminho, codificacao=None, separador=None):
    """Le um CSV detectando codificacao e separador quando nao informados."""
    if not os.path.exists(caminho):
        raise ErroLeitura("arquivo nao encontrado: %s" % caminho)
    with open(caminho, "rb") as arquivo:
        bruto = arquivo.read()
    if not bruto.strip():
        raise ErroLeitura("arquivo vazio: %s" % caminho)
    if codificacao:
        texto = bruto.decode(codificacao, errors="replace")
    else:
        texto, codificacao = _decodificar(bruto)
    if separador is None:
        separador = _detectar_separador(texto[:4096])
    leitor = csv.reader(io.StringIO(texto), delimiter=separador)
    linhas = [linha for linha in leitor if any(celula.strip() for celula in linha)]
    if not linhas:
        raise ErroLeitura("nenhuma linha com dados em %s" % caminho)
    cabecalho = [celula.strip() for celula in linhas[0]]
    return Tabela(cabecalho, linhas[1:], codificacao, separador)


def ler_xlsx(caminho, aba=None):
    """Le uma aba de .xlsx. Requer openpyxl."""
    if not os.path.exists(caminho):
        raise ErroLeitura("arquivo nao encontrado: %s" % caminho)
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise ErroLeitura(
            "para ler .xlsx instale o extra: pip install planilha-check[xlsx]"
        )
    livro = load_workbook(caminho, read_only=True, data_only=True)
    try:
        if aba:
            if aba not in livro.sheetnames:
                raise ErroLeitura(
                    "aba '%s' nao existe (abas: %s)" % (aba, ", ".join(livro.sheetnames))
                )
            planilha = livro[aba]
        else:
            planilha = livro[livro.sheetnames[0]]
        linhas = []
        for linha in planilha.iter_rows(values_only=True):
            if any(celula not in (None, "") for celula in linha):
                linhas.append(["" if c is None else c for c in linha])
        if not linhas:
            raise ErroLeitura("aba vazia em %s" % caminho)
        cabecalho = [str(c).strip() for c in linhas[0]]
        return Tabela(cabecalho, linhas[1:], aba=planilha.title)
    finally:
        livro.close()


def ler(caminho, aba=None):
    """Escolhe o leitor pela extensao do arquivo."""
    extensao = os.path.splitext(caminho)[1].lower()
    if extensao in (".xlsx", ".xlsm"):
        return ler_xlsx(caminho, aba=aba)
    if extensao in (".csv", ".txt", ".tsv"):
        return ler_csv(caminho)
    raise ErroLeitura(
        "formato nao suportado: %s (use .csv, .txt, .tsv ou .xlsx)" % extensao
    )
