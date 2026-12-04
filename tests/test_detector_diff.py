"""Testes do detector de esquema e do comparador de versoes."""

import pytest

from planilha_check import comparador, detector, leitores


def tabela(cabecalho, linhas, aba=None):
    return leitores.Tabela(cabecalho, linhas, aba=aba)


# ------------------------------------------------------------------ detector

def test_detector_reconhece_tipos_brasileiros():
    t = tabela(
        ["nome", "cpf", "nascimento", "valor", "uf", "email", "telefone"],
        [
            ["Ana", "529.982.247-25", "01/02/1990", "1.234,56", "SP", "ana@exemplo.com", "(11) 99999-8888"],
            ["Bruno", "390.533.447-05", "03/04/1985", "250,00", "RJ", "bruno@exemplo.com", "(21) 98888-7777"],
            ["Carla", "153.509.460-56", "05/06/1999", "99,90", "MG", "carla@exemplo.com", "(31) 97777-6666"],
        ],
    )
    sugerido, detalhes = detector.sugerir_esquema(t)
    tipos = dict((c["nome"], c["tipo"]) for c in sugerido["colunas"])
    assert tipos["cpf"] == "cpf"
    assert tipos["nascimento"] == "data"
    assert tipos["valor"] == "moeda"
    assert tipos["uf"] == "uf"
    assert tipos["email"] == "email"
    assert tipos["nome"] == "texto"
    assert all(item["confianca"] > 0.9 for item in detalhes)


def test_detector_marca_obrigatorio_e_unico():
    t = tabela(["codigo", "obs"], [["A1", "x"], ["A2", ""]])
    sugerido, _ = detector.sugerir_esquema(t)
    colunas = dict((c["nome"], c) for c in sugerido["colunas"])
    assert colunas["codigo"].get("obrigatorio") is True
    assert colunas["codigo"].get("unico") is True
    assert not colunas["obs"].get("obrigatorio")


def test_detector_nao_inventa_tipo_para_texto_livre():
    t = tabela(["frase"], [["bom dia"], ["tudo bem"], ["até logo"]])
    sugerido, _ = detector.sugerir_esquema(t)
    assert sugerido["colunas"][0]["tipo"] == "texto"


def test_detector_gera_esquema_que_valida_o_proprio_arquivo():
    from planilha_check import esquema, validacao
    t = tabela(
        ["cpf", "uf", "nascimento"],
        [["529.982.247-25", "SP", "01/02/1990"], ["390.533.447-05", "RJ", "03/04/1985"]],
    )
    sugerido, _ = detector.sugerir_esquema(t)
    resultado = validacao.validar(t, esquema.Esquema.de_dicionario(sugerido))
    assert resultado.total_erros == 0


# ---------------------------------------------------------------- comparador

ANTIGA = tabela(
    ["pedido", "valor", "status"],
    [["P1", "10,00", "aberto"], ["P2", "20,00", "aberto"], ["P3", "30,00", "aberto"]],
)
NOVA = tabela(
    ["pedido", "valor", "status"],
    [["P1", "10,00", "fechado"], ["P2", "25,00", "aberto"], ["P4", "40,00", "aberto"]],
)


def test_comparador_conta_adicionadas_removidas_alteradas():
    resultado = comparador.comparar(ANTIGA, NOVA, "pedido")
    assert resultado["adicionadas"] == 1
    assert resultado["removidas"] == 1
    assert resultado["alteradas"] == 2
    assert resultado["colunas_so_na_antiga"] == []


def test_comparador_mostra_antes_e_depois():
    resultado = comparador.comparar(ANTIGA, NOVA, "pedido")
    mudanca = [m for m in resultado["mudancas"]
               if m["tipo"] == "alterada" and m["chave"] == "P1"][0]
    assert mudanca["coluna"] == "status"
    assert (mudanca["antes"], mudanca["depois"]) == ("aberto", "fechado")


def test_comparador_detecta_coluna_nova():
    nova = tabela(["pedido", "valor", "status", "obs"],
                  [["P1", "10,00", "aberto", ""], ["P2", "20,00", "aberto", ""],
                   ["P3", "30,00", "aberto", ""]])
    resultado = comparador.comparar(ANTIGA, nova, "pedido")
    assert resultado["colunas_so_na_nova"] == ["obs"]
    assert resultado["mudancas"] == []


def test_comparador_sem_chave_compara_por_posicao():
    resultado = comparador.comparar(ANTIGA, NOVA)
    assert resultado["linhas_antigas"] == 3
    assert resultado["linhas_novas"] == 3
    assert resultado["adicionadas"] == 0


def test_comparador_reclama_de_chave_inexistente():
    with pytest.raises(ValueError) as erro:
        comparador.comparar(ANTIGA, NOVA, "nao_existe")
    assert "nao existe" in str(erro.value)


def test_comparador_ignora_diferenca_de_acento_e_caixa():
    antiga = tabela(["nome"], [["Joao"]])
    nova = tabela(["nome"], [["JOÃO"]])
    resultado = comparador.comparar(antiga, nova)
    assert resultado["mudancas"] == []


def test_comparador_gera_html(tmp_path):
    from planilha_check import relatorio
    resultado = comparador.comparar(ANTIGA, NOVA, "pedido")
    destino = str(tmp_path / "diff.html")
    relatorio.gerar_html_comparacao(resultado, destino)
    conteudo = open(destino, encoding="utf-8").read()
    assert "adicionadas" in conteudo
    assert "P4" in conteudo
