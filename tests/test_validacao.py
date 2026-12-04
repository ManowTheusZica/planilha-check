# -*- coding: utf-8 -*-
"""Testes de leitura, validacao, relatorio e linha de comando."""

import json
import os

import pytest

from planilha_check import cli, esquema, leitores, relatorio, validacao

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXEMPLOS = os.path.join(RAIZ, "examples")
FIXTURES = os.path.join(RAIZ, "tests", "fixtures")
CSV = os.path.join(FIXTURES, "clientes_sujo.csv")
SCHEMA = os.path.join(EXEMPLOS, "esquema.json")


def test_le_csv_detecta_separador_e_codificacao():
    tabela = leitores.ler_csv(CSV)
    assert tabela.separador == ";"
    assert tabela.codificacao.startswith("utf-8")
    assert tabela.cabecalho[0] == "nome"
    assert len(tabela) == 6


def test_le_csv_latin1(tmp_path):
    caminho = tmp_path / "latin.csv"
    caminho.write_bytes("nome;uf\nJoão;SP\n".encode("latin-1"))
    tabela = leitores.ler_csv(str(caminho))
    assert tabela.linhas[0][0] == "João"
    assert tabela.codificacao in ("cp1252", "latin-1")


def test_csv_com_bom(tmp_path):
    caminho = tmp_path / "bom.csv"
    caminho.write_bytes("\ufeffnome;uf\nAna;SP\n".encode("utf-8"))
    tabela = leitores.ler_csv(str(caminho))
    assert tabela.cabecalho[0] == "nome"


def test_formato_nao_suportado(tmp_path):
    caminho = tmp_path / "dados.pdf"
    caminho.write_text("x")
    with pytest.raises(leitores.ErroLeitura):
        leitores.ler(str(caminho))


def test_esquema_carrega_e_valida_tipos():
    esquema_carregado = esquema.carregar(SCHEMA)
    assert esquema_carregado.nome == "cadastro de clientes"
    assert [c.nome for c in esquema_carregado.colunas][:3] == ["nome", "cpf", "nascimento"]
    assert esquema_carregado.por_nome()["cpf"].unico is True


def test_esquema_tipo_invalido(tmp_path):
    caminho = tmp_path / "ruim.json"
    caminho.write_text(json.dumps({"colunas": [{"nome": "x", "tipo": "inexistente"}]}))
    with pytest.raises(esquema.ErroEsquema):
        esquema.carregar(str(caminho))


def test_esquema_sem_colunas(tmp_path):
    caminho = tmp_path / "vazio.json"
    caminho.write_text("{}")
    with pytest.raises(esquema.ErroEsquema):
        esquema.carregar(str(caminho))


def test_validacao_encontra_os_erros_esperados():
    tabela = leitores.ler_csv(CSV)
    resultado = validacao.validar(tabela, esquema.carregar(SCHEMA))
    mensagens = [(e.linha, e.coluna) for e in resultado.erros]

    assert resultado.total_linhas == 6
    assert not resultado.aprovado
    # CPF invalido (111.111.111-11) na linha 3
    assert (3, "cpf") in mensagens
    # data impossivel 31/02 na linha 3
    assert (3, "nascimento") in mensagens
    # e-mail sem dominio na linha 3
    assert (3, "email") in mensagens
    # UF inexistente na linha 4
    assert (4, "uf") in mensagens
    # CPF repetido na linha 5
    assert any(e.linha == 5 and e.coluna == "cpf" and "repetido" in e.mensagem for e in resultado.erros)
    # obrigatorios vazios na linha 6
    assert any(e.linha == 6 and e.coluna == "cpf" and "obrigatorio" in e.mensagem for e in resultado.erros)
    # salario negativo na linha 7
    assert any(e.linha == 7 and e.coluna == "salario" and "minimo" in e.mensagem for e in resultado.erros)


def test_linhas_ok_e_taxa():
    tabela = leitores.ler_csv(CSV)
    resultado = validacao.validar(tabela, esquema.carregar(SCHEMA))
    assert resultado.linhas_ok == resultado.total_linhas - resultado.linhas_com_erro
    assert 0 < resultado.taxa_ok < 100
    assert sum(n for _, n in resultado.erros_por_coluna()) == resultado.total_erros


def test_arquivo_limpo_aprovado(tmp_path):
    caminho = tmp_path / "limpo.csv"
    caminho.write_text(
        "nome;cpf;nascimento;salario;uf;email;status\n"
        "Ana Paula;529.982.247-25;12/03/1990;4.250,00;SP;ana@exemplo.com;ativo\n"
    )
    resultado = validacao.validar(leitores.ler_csv(str(caminho)), esquema.carregar(SCHEMA))
    assert resultado.aprovado, [e.mensagem for e in resultado.erros]


def test_colunas_faltando(tmp_path):
    caminho = tmp_path / "parcial.csv"
    caminho.write_text("nome;cpf\nAna;529.982.247-25\n")
    resultado = validacao.validar(leitores.ler_csv(str(caminho)), esquema.carregar(SCHEMA))
    assert "uf" in resultado.colunas_faltando
    assert not resultado.aprovado


def test_relatorio_html_gerado(tmp_path):
    tabela = leitores.ler_csv(CSV)
    resultado = validacao.validar(tabela, esquema.carregar(SCHEMA))
    destino = str(tmp_path / "relatorio.html")
    relatorio.gerar_html(resultado, destino)
    conteudo = open(destino, encoding="utf-8").read()
    assert "<!DOCTYPE html>" in conteudo
    assert "CPF invalido" in conteudo
    assert "linhas com erro" in conteudo.lower()


def test_resumo_texto():
    resultado = validacao.validar(leitores.ler_csv(CSV), esquema.carregar(SCHEMA))
    resumo = relatorio.resumo_texto(resultado, limite=3)
    assert "REPROVADO" in resumo
    assert "linha 3" in resumo


def test_cli_sai_com_um_quando_reprova(tmp_path, capsys):
    destino = str(tmp_path / "saida.html")
    codigo = cli.principal([CSV, "--schema", SCHEMA, "--html", destino, "--max-erros", "2"])
    saida = capsys.readouterr().out
    assert codigo == 1
    assert "REPROVADO" in saida
    assert os.path.exists(destino)


def test_cli_sai_com_zero_quando_aprova(tmp_path):
    caminho = tmp_path / "limpo.csv"
    caminho.write_text(
        "nome;cpf;nascimento;salario;uf;email;status\n"
        "Ana Paula;529.982.247-25;12/03/1990;4.250,00;SP;ana@exemplo.com;ativo\n"
    )
    codigo = cli.principal([str(caminho), "--schema", SCHEMA, "-q"])
    assert codigo == 0


def test_cli_json_saida(tmp_path):
    destino = str(tmp_path / "res.json")
    cli.principal([CSV, "--schema", SCHEMA, "--json", destino, "-q"])
    dados = json.load(open(destino, encoding="utf-8"))
    assert dados["total_linhas"] == 6
    assert dados["aprovado"] is False
    assert dados["erros"]


def test_cli_erro_de_esquema(tmp_path, capsys):
    caminho = tmp_path / "x.json"
    caminho.write_text("{}")
    codigo = cli.principal([CSV, "--schema", str(caminho), "-q"])
    assert codigo == 2
    assert "erro no esquema" in capsys.readouterr().err
