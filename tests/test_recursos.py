"""Testes das capacidades novas: XLSX sem openpyxl, varias abas, regras e sem teto."""

import os
import zipfile

import pytest

from planilha_check import esquema, leitores, relatorio, validacao


# --------------------------------------------------------------- xlsx de teste

CONTEUDO = """<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
  <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
  <Default Extension="xml" ContentType="application/xml"/>
  <Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>
  <Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>
  <Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>
  <Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>
</Types>"""

RELACOES = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
  <Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet2.xml"/>
  <Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>
  <Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>
</Relationships>"""

RELACOES_RAIZ = """<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
  <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>
</Relationships>"""

LIVRO = """<?xml version="1.0" encoding="UTF-8"?>
<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
 xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
  <sheets>
    <sheet name="Clientes" sheetId="1" r:id="rId1"/>
    <sheet name="Pedidos" sheetId="2" r:id="rId2"/>
  </sheets>
</workbook>"""

TEXTOS = """<?xml version="1.0" encoding="UTF-8"?>
<sst xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" count="6" uniqueCount="6">
  <si><t>nome</t></si>
  <si><t>cpf</t></si>
  <si><t>nascimento</t></si>
  <si><t>Ana Paula</t></si>
  <si><t>pedido</t></si>
  <si><t>valor</t></si>
</sst>"""

ESTILOS = """<?xml version="1.0" encoding="UTF-8"?>
<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <numFmts count="0"/>
  <cellXfs count="2">
    <xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
    <xf numFmtId="14" fontId="0" fillId="0" borderId="0" applyNumberFormat="1"/>
  </cellXfs>
</styleSheet>"""

ABA_CLIENTES = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1">
      <c r="A1" t="s"><v>0</v></c>
      <c r="B1" t="s"><v>1</v></c>
      <c r="C1" t="s"><v>2</v></c>
    </row>
    <row r="2">
      <c r="A2" t="s"><v>3</v></c>
      <c r="B2" t="inlineStr"><is><t>529.982.247-25</t></is></c>
      <c r="C2" s="1"><v>32874</v></c>
    </row>
    <row r="3">
      <c r="A3" t="inlineStr"><is><t>Bruno</t></is></c>
      <c r="B3" t="inlineStr"><is><t>111.111.111-11</t></is></c>
      <c r="C3" s="1"><v>40000</v></c>
    </row>
  </sheetData>
</worksheet>"""

ABA_PEDIDOS = """<?xml version="1.0" encoding="UTF-8"?>
<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
  <sheetData>
    <row r="1">
      <c r="A1" t="s"><v>4</v></c>
      <c r="B1" t="s"><v>5</v></c>
    </row>
    <row r="2">
      <c r="A2" t="inlineStr"><is><t>P1</t></is></c>
      <c r="B2"><v>199.9</v></c>
    </row>
  </sheetData>
</worksheet>"""


def criar_xlsx(caminho):
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as arquivo:
        arquivo.writestr("[Content_Types].xml", CONTEUDO)
        arquivo.writestr("_rels/.rels", RELACOES_RAIZ)
        arquivo.writestr("xl/workbook.xml", LIVRO)
        arquivo.writestr("xl/_rels/workbook.xml.rels", RELACOES)
        arquivo.writestr("xl/sharedStrings.xml", TEXTOS)
        arquivo.writestr("xl/styles.xml", ESTILOS)
        arquivo.writestr("xl/worksheets/sheet1.xml", ABA_CLIENTES)
        arquivo.writestr("xl/worksheets/sheet2.xml", ABA_PEDIDOS)
    return caminho


@pytest.fixture()
def xlsx(tmp_path):
    return criar_xlsx(str(tmp_path / "dados.xlsx"))


# ------------------------------------------------------------------- leitura

def test_lista_abas_na_ordem(xlsx):
    assert leitores.listar_abas(xlsx) == ["Clientes", "Pedidos"]


def test_le_aba_compartilhados_inline_e_data(xlsx):
    tabela = leitores.ler_xlsx(xlsx)
    assert tabela.aba == "Clientes"
    assert tabela.cabecalho == ["nome", "cpf", "nascimento"]
    assert tabela.linhas[0][0] == "Ana Paula"
    assert tabela.linhas[0][1] == "529.982.247-25"
    # 32874 = 01/01/1990 no calendario do Excel
    assert tabela.linhas[0][2] == "01/01/1990"
    assert tabela.linhas[1][2] == "06/07/2009"


def test_le_aba_escolhida(xlsx):
    tabela = leitores.ler_xlsx(xlsx, aba="Pedidos")
    assert tabela.cabecalho == ["pedido", "valor"]
    assert tabela.linhas[0] == ["P1", "199.9"]


def test_aba_inexistente_reclama(xlsx):
    with pytest.raises(leitores.ErroLeitura) as erro:
        leitores.ler_xlsx(xlsx, aba="Nada")
    assert "Clientes" in str(erro.value)


def test_le_todas_as_abas(xlsx):
    abas = leitores.ler_todas_abas(xlsx)
    assert [nome for nome, _ in abas] == ["Clientes", "Pedidos"]
    assert len(abas[1][1]) == 1


def test_leitura_nao_precisa_de_openpyxl(xlsx, monkeypatch):
    import builtins
    original = builtins.__import__

    def bloqueado(nome, *args, **kwargs):
        if nome == "openpyxl":
            raise ImportError("openpyxl proibido neste teste")
        return original(nome, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", bloqueado)
    assert len(leitores.ler_xlsx(xlsx)) == 2


# -------------------------------------------------------------------- regras

ESQUEMA_REGRA = {
    "nome": "pedidos",
    "colunas": [
        {"nome": "pedido", "tipo": "texto", "obrigatorio": True},
        {"nome": "entrada", "tipo": "data", "obrigatorio": True},
        {"nome": "saida", "tipo": "data", "obrigatorio": True},
        {"nome": "status", "tipo": "texto", "opcoes": ["aberto", "fechado"]},
        {"nome": "motivo", "tipo": "texto"},
        {"nome": "base", "tipo": "moeda"},
        {"nome": "extra", "tipo": "moeda"},
        {"nome": "total", "tipo": "moeda"},
    ],
    "regras": [
        {"tipo": "comparar", "coluna": "saida", "operador": ">=", "referencia": "entrada",
         "mensagem": "saída anterior à entrada"},
        {"tipo": "exigir_se", "coluna": "motivo",
         "quando": {"coluna": "status", "valor": "fechado"}},
        {"tipo": "soma", "colunas": ["base", "extra"], "operador": "==",
         "referencia": "total"},
    ],
}

CABECALHO_REGRA = ["pedido", "entrada", "saida", "status", "motivo", "base", "extra", "total"]


def tabela_regra(linhas):
    return leitores.Tabela(CABECALHO_REGRA, linhas)


def test_regra_de_comparacao_pega_data_invertida():
    tabela = tabela_regra([
        ["P1", "01/02/2026", "10/02/2026", "aberto", "", "10,00", "0,00", "10,00"],
        ["P2", "20/02/2026", "10/02/2026", "aberto", "", "10,00", "0,00", "10,00"],
    ])
    resultado = validacao.validar(tabela, esquema.Esquema.de_dicionario(ESQUEMA_REGRA))
    assert resultado.total_erros == 1
    erro = resultado.erros[0]
    assert (erro.linha, erro.coluna) == (3, "saida")
    assert "anterior" in erro.mensagem


def test_regra_de_comparacao_ignora_campo_vazio():
    tabela = tabela_regra([["P1", "", "", "aberto", "", "10,00", "0,00", "10,00"]])
    resultado = validacao.validar(tabela, esquema.Esquema.de_dicionario(ESQUEMA_REGRA))
    assert resultado.total_erros == 2  # so os dois obrigatorios vazios


def test_regra_condicional_exige_motivo():
    tabela = tabela_regra([
        ["P1", "01/02/2026", "02/02/2026", "fechado", "", "10,00", "0,00", "10,00"],
        ["P2", "01/02/2026", "02/02/2026", "aberto", "", "10,00", "0,00", "10,00"],
    ])
    resultado = validacao.validar(tabela, esquema.Esquema.de_dicionario(ESQUEMA_REGRA))
    assert resultado.total_erros == 1
    erro = resultado.erros[0]
    assert (erro.linha, erro.coluna) == (2, "motivo")
    assert "obrigatório" in erro.mensagem


def test_regra_de_soma_pega_total_errado():
    tabela = tabela_regra([
        ["P1", "01/02/2026", "02/02/2026", "aberto", "", "10,00", "5,00", "15,00"],
        ["P2", "01/02/2026", "02/02/2026", "aberto", "", "10,00", "5,00", "16,00"],
    ])
    resultado = validacao.validar(tabela, esquema.Esquema.de_dicionario(ESQUEMA_REGRA))
    assert resultado.total_erros == 1
    assert resultado.erros[0].linha == 3
    assert resultado.erros[0].coluna == "total"
    assert "soma" in resultado.erros[0].mensagem


def test_regra_com_coluna_inexistente_falha_no_esquema():
    dados = dict(ESQUEMA_REGRA)
    dados["regras"] = [{"tipo": "comparar", "coluna": "saida",
                        "operador": ">=", "referencia": "nao_existe"}]
    with pytest.raises(esquema.ErroEsquema) as erro:
        esquema.Esquema.de_dicionario(dados)
    assert "nao existe" in str(erro.value) or "nao esta" in str(erro.value)


# ------------------------------------------------------------- relatorio grande

def test_relatorio_nao_tem_teto_de_erros(tmp_path):
    linhas = [["", "", "", "", "", "", "", ""] for _ in range(1500)]
    tabela = tabela_regra(linhas)
    resultado = validacao.validar(tabela, esquema.Esquema.de_dicionario(ESQUEMA_REGRA))
    assert resultado.total_erros > 3000

    destino = str(tmp_path / "grande.html")
    relatorio.gerar_html(resultado, destino)
    conteudo = open(destino, encoding="utf-8").read()
    assert conteudo.count("<tr>") > 3000
    assert "Mostrando os primeiros" not in conteudo
    assert os.path.getsize(destino) < 8 * 1024 * 1024
