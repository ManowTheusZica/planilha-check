# -*- coding: utf-8 -*-
"""Testes dos valores brasileiros: documentos, numeros e datas."""

import datetime

from planilha_check import valores


def test_cpf_valido_com_e_sem_mascara():
    assert valores.validar_cpf("529.982.247-25")
    assert valores.validar_cpf("52998224725")


def test_cpf_invalido_digito_errado():
    assert not valores.validar_cpf("111.111.111-11")
    assert not valores.validar_cpf("529.982.247-26")


def test_cpf_tamanho_errado():
    assert not valores.validar_cpf("123")
    assert not valores.validar_cpf("")


def test_cnpj_valido_e_invalido():
    assert valores.validar_cnpj("11.222.333/0001-81")
    assert not valores.validar_cnpj("11.222.333/0001-82")
    assert not valores.validar_cnpj("00.000.000/0000-00")


def test_decimal_formatos():
    assert valores.parse_decimal("1.234,56") == 1234.56
    assert valores.parse_decimal("1234,56") == 1234.56
    assert valores.parse_decimal("1234.56") == 1234.56
    assert valores.parse_decimal("R$ 1.234,56") == 1234.56
    assert valores.parse_decimal("(150,00)") == -150.0
    assert valores.parse_decimal(42) == 42.0


def test_decimal_invalido():
    for ruim in ["", "abc", "12,34.56"]:
        try:
            valores.parse_decimal(ruim)
        except ValueError:
            continue
        raise AssertionError("deveria falhar: %r" % ruim)


def test_inteiro_rejeita_fracao():
    assert valores.parse_inteiro("1.000") == 1000
    try:
        valores.parse_inteiro("10,5")
    except ValueError:
        pass
    else:
        raise AssertionError("deveria rejeitar 10,5")


def test_datas():
    assert valores.parse_data("12/03/1990") == datetime.date(1990, 3, 12)
    assert valores.parse_data("1990-03-12") == datetime.date(1990, 3, 12)
    assert valores.parse_data("05.07.1978") == datetime.date(1978, 7, 5)
    assert valores.parse_data(datetime.datetime(2020, 1, 2, 10, 0)) == datetime.date(2020, 1, 2)


def test_data_invalida():
    for ruim in ["31/02/1985", "", "ontem"]:
        try:
            valores.parse_data(ruim)
        except ValueError:
            continue
        raise AssertionError("deveria falhar: %r" % ruim)


def test_booleano():
    assert valores.parse_booleano("sim") is True
    assert valores.parse_booleano("Nao") is False
    assert valores.parse_booleano("1") is True
    assert valores.parse_booleano("0") is False


def test_email_uf_cep_telefone_placa():
    assert valores.validar_email("a@b.com.br")
    assert not valores.validar_email("a@b")
    assert valores.validar_uf("sp")
    assert not valores.validar_uf("XX")
    assert valores.validar_cep("01310-100")
    assert not valores.validar_cep("123")
    assert valores.validar_telefone("(11) 96190-8008")
    assert valores.validar_telefone("(11) 3255-1000")
    assert not valores.validar_telefone("1234")
    assert valores.validar_placa("ABC1234")
    assert valores.validar_placa("ABC1D23")
    assert not valores.validar_placa("AB1234")


def test_sem_acento():
    assert valores.sem_acento("Inativo") == "Inativo"
    assert valores.sem_acento("nao") == "nao"
