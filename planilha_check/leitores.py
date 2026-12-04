"""Leitura de CSV e XLSX com deteccao de codificacao e separador.

O objetivo e' abrir o arquivo que a pessoa tem na mao, sem pedir que ela
converta nada: CSV em latin-1 do Excel antigo, separado por ponto e virgula,
com BOM de utf-8, ou qualquer aba de um .xlsx.

O leitor de XLSX usa apenas a biblioteca padrao (zipfile + XML): nada de
openpyxl, entao funciona no navegador e em maquina sem internet.
"""

from __future__ import annotations

import csv
import datetime
import io
import os
import re
import zipfile
from xml.etree import ElementTree

CODIFICACOES = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
SEPARADORES = (";", ",", "\t", "|")

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
NS_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
NS_PKG = "{http://schemas.openxmlformats.org/package/2006/relationships}"

# formatos numericos embutidos do Excel que representam data/hora
FORMATOS_DATA = set(range(14, 23)) | set(range(45, 48))

_EPOCA_EXCEL = datetime.datetime(1899, 12, 30)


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


# ---------------------------------------------------------------- XLSX (stdlib)

def _texto(elemento):
    """Junta todo o texto de um elemento (sharedStrings usa varios <t>)."""
    if elemento is None:
        return ""
    return "".join(no.text or "" for no in elemento.iter(NS + "t"))


def _coluna_da_referencia(referencia):
    """'AB12' -> 27 (indice zero)."""
    letras = re.match(r"([A-Z]+)", referencia or "")
    if not letras:
        return None
    indice = 0
    for letra in letras.group(1):
        indice = indice * 26 + (ord(letra) - 64)
    return indice - 1


def _formatos_de_data(arquivo):
    """Conjunto de indices de estilo que representam data."""
    if "xl/styles.xml" not in arquivo.namelist():
        return set()
    raiz = ElementTree.fromstring(arquivo.read("xl/styles.xml"))
    personalizados = {}
    for formato in raiz.iter(NS + "numFmt"):
        codigo = (formato.get("formatCode") or "").lower()
        codigo = re.sub(r"\[[^\]]*\]|\"[^\"]*\"", "", codigo)
        if re.search(r"[dmy]", codigo):
            personalizados[int(formato.get("numFmtId", "0"))] = True
    estilos = set()
    xfs = raiz.find(NS + "cellXfs")
    if xfs is None:
        return estilos
    for posicao, xf in enumerate(xfs.findall(NS + "xf")):
        identificador = int(xf.get("numFmtId", "0"))
        if identificador in FORMATOS_DATA or identificador in personalizados:
            estilos.add(posicao)
    return estilos


def _valor_celula(celula, textos, estilos):
    tipo = celula.get("t")
    valor = celula.find(NS + "v")
    if tipo == "inlineStr":
        return _texto(celula.find(NS + "is"))
    if valor is None:
        return ""
    bruto = valor.text or ""
    if tipo == "s":
        try:
            return textos[int(bruto)]
        except (ValueError, IndexError):
            return ""
    if tipo in ("str", "e"):
        return bruto
    if tipo == "b":
        return "sim" if bruto == "1" else "nao"
    # numero: pode ser data formatada pelo Excel (numero de serie)
    estilo = celula.get("s")
    if estilo is not None and int(estilo) in estilos:
        try:
            momento = _EPOCA_EXCEL + datetime.timedelta(days=float(bruto))
        except ValueError:
            return bruto
        if momento.hour or momento.minute:
            return momento.strftime("%d/%m/%Y %H:%M")
        return momento.strftime("%d/%m/%Y")
    if bruto.endswith(".0"):
        return bruto[:-2]
    return bruto


def _linhas_da_aba(arquivo, caminho_aba, textos, estilos):
    raiz = ElementTree.fromstring(arquivo.read(caminho_aba))
    linhas = []
    for linha in raiz.iter(NS + "row"):
        celulas = {}
        for celula in linha.findall(NS + "c"):
            indice = _coluna_da_referencia(celula.get("r"))
            if indice is None:
                continue
            celulas[indice] = _valor_celula(celula, textos, estilos)
        if not celulas:
            continue
        largura = max(celulas) + 1
        valores = [celulas.get(posicao, "") for posicao in range(largura)]
        if any(str(v).strip() for v in valores):
            linhas.append(valores)
    return linhas


def _mapa_de_abas(arquivo):
    """[(nome, caminho interno)] na ordem em que aparecem no Excel."""
    livro = ElementTree.fromstring(arquivo.read("xl/workbook.xml"))
    caminhos = {}
    rels = "xl/_rels/workbook.xml.rels"
    if rels in arquivo.namelist():
        raiz = ElementTree.fromstring(arquivo.read(rels))
        for rel in raiz.findall(NS_PKG + "Relationship"):
            alvo = (rel.get("Target") or "").lstrip("/")
            if not alvo.startswith("xl/"):
                alvo = "xl/" + alvo
            caminhos[rel.get("Id")] = alvo
    saida = []
    for aba in livro.iter(NS + "sheet"):
        identificador = aba.get(NS_REL + "id")
        caminho_aba = caminhos.get(identificador)
        if not caminho_aba or caminho_aba not in arquivo.namelist():
            continue
        saida.append((aba.get("name") or "aba%d" % (len(saida) + 1), caminho_aba))
    return saida


def listar_abas(caminho):
    """Nomes das abas de um .xlsx, na ordem do arquivo."""
    if not os.path.exists(caminho):
        raise ErroLeitura("arquivo nao encontrado: %s" % caminho)
    try:
        with zipfile.ZipFile(caminho) as arquivo:
            return [nome for nome, _ in _mapa_de_abas(arquivo)]
    except zipfile.BadZipFile:
        raise ErroLeitura("arquivo .xlsx invalido ou corrompido: %s" % caminho)


def _ler_aba(caminho, aba=None):
    if not os.path.exists(caminho):
        raise ErroLeitura("arquivo nao encontrado: %s" % caminho)
    try:
        with zipfile.ZipFile(caminho) as arquivo:
            abas = _mapa_de_abas(arquivo)
            if not abas:
                raise ErroLeitura("nenhuma aba encontrada em %s" % caminho)
            nomes = [nome for nome, _ in abas]
            if aba:
                if aba not in nomes:
                    raise ErroLeitura(
                        "aba '%s' nao existe (abas: %s)" % (aba, ", ".join(nomes))
                    )
                escolhida = dict(abas)[aba]
            else:
                aba = nomes[0]
                escolhida = abas[0][1]

            textos = []
            if "xl/sharedStrings.xml" in arquivo.namelist():
                raiz = ElementTree.fromstring(arquivo.read("xl/sharedStrings.xml"))
                textos = [_texto(item) for item in raiz.findall(NS + "si")]

            linhas = _linhas_da_aba(arquivo, escolhida, textos, _formatos_de_data(arquivo))
    except zipfile.BadZipFile:
        raise ErroLeitura("arquivo .xlsx invalido ou corrompido: %s" % caminho)

    linhas = [linha for linha in linhas if any(str(c).strip() for c in linha)]
    if not linhas:
        raise ErroLeitura("aba vazia em %s" % caminho)
    cabecalho = [str(c).strip() for c in linhas[0]]
    corpo = [[str(c) if c is not None else "" for c in linha] for linha in linhas[1:]]
    return Tabela(cabecalho, corpo, codificacao="xlsx", aba=aba)


def ler_xlsx(caminho, aba=None):
    """Le uma aba de .xlsx usando apenas a biblioteca padrao."""
    return _ler_aba(caminho, aba=aba)


def ler_todas_abas(caminho):
    """Le todas as abas de um .xlsx: [(nome, Tabela)]."""
    if not os.path.exists(caminho):
        raise ErroLeitura("arquivo nao encontrado: %s" % caminho)
    saida = []
    for nome in listar_abas(caminho):
        try:
            saida.append((nome, ler_xlsx(caminho, aba=nome)))
        except ErroLeitura:
            # aba vazia nao e' erro fatal quando existe outra com dados
            continue
    if not saida:
        raise ErroLeitura("nenhuma aba com dados em %s" % caminho)
    return saida


def ler(caminho, aba=None, todas_abas=False):
    """Escolhe o leitor pela extensao do arquivo."""
    extensao = os.path.splitext(caminho)[1].lower()
    if extensao in (".xlsx", ".xlsm"):
        if todas_abas:
            return ler_todas_abas(caminho)
        return ler_xlsx(caminho, aba=aba)
    if extensao in (".csv", ".txt", ".tsv"):
        return ler_csv(caminho)
    raise ErroLeitura(
        "formato nao suportado: %s (use .csv, .txt, .tsv ou .xlsx)" % extensao
    )
