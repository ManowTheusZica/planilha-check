"""Validadores e conversores de valores no formato brasileiro.

Tudo aqui e' stdlib: o pacote nao depende de nada para validar CPF, CNPJ,
data dd/mm/aaaa ou decimal com virgula.
"""

from __future__ import annotations

import datetime
import re
import unicodedata

UFS = {
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS",
    "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO", "RR", "SC",
    "SP", "SE", "TO",
}

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
_PLACA_ANTIGA = re.compile(r"^[A-Z]{3}[0-9]{4}$")
_PLACA_MERCOSUL = re.compile(r"^[A-Z]{3}[0-9][A-Z][0-9]{2}$")


def somente_digitos(valor):
    """Devolve apenas os digitos de um texto."""
    if valor is None:
        return ""
    return re.sub(r"\D", "", str(valor))


def limpar_texto(valor):
    """Remove espacos sobrando e normaliza espacos internos."""
    if valor is None:
        return ""
    if not isinstance(valor, str):
        return valor
    return re.sub(r"\s+", " ", valor).strip()


def sem_acento(texto):
    """Remove acentos, util para comparar categorias."""
    if texto is None:
        return ""
    decomposto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in decomposto if not unicodedata.combining(c))


def validar_cpf(valor):
    """Valida CPF pelo digito verificador. Aceita com ou sem mascara."""
    digitos = somente_digitos(valor)
    if len(digitos) != 11:
        return False
    if digitos == digitos[0] * 11:
        return False
    for tamanho in (9, 10):
        soma = sum(int(digitos[i]) * ((tamanho + 1) - i) for i in range(tamanho))
        resto = (soma * 10) % 11
        if resto == 10:
            resto = 0
        if resto != int(digitos[tamanho]):
            return False
    return True


def validar_cnpj(valor):
    """Valida CNPJ pelo digito verificador. Aceita com ou sem mascara."""
    digitos = somente_digitos(valor)
    if len(digitos) != 14:
        return False
    if digitos == digitos[0] * 14:
        return False
    pesos1 = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    pesos2 = [6] + pesos1
    for pesos, posicao in ((pesos1, 12), (pesos2, 13)):
        soma = sum(int(digitos[i]) * pesos[i] for i in range(posicao))
        resto = soma % 11
        digito = 0 if resto < 2 else 11 - resto
        if digito != int(digitos[posicao]):
            return False
    return True


def _resolver_separadores(texto):
    """Decide qual separador e' decimal quando os dois aparecem.

    Aceita 1.234,56 (pt-BR), 1,234.56 (en-US), 1234.56, 1.000 e 1234,5.
    Rejeita agrupamento invalido, como 12,34.56.
    """
    tem_virgula = "," in texto
    tem_ponto = "." in texto

    if tem_virgula and tem_ponto:
        decimal = "," if texto.rfind(",") > texto.rfind(".") else "."
        milhar = "." if decimal == "," else ","
        partes = texto.split(decimal)
        if len(partes) != 2:
            raise ValueError("mais de um separador decimal")
        inteira, fracao = partes
        if not fracao.isdigit() or len(fracao) == 0:
            raise ValueError("parte decimal invalida")
        if milhar in inteira:
            grupos = inteira.split(milhar)
            if len(grupos[0]) > 3 or any(len(g) != 3 for g in grupos[1:]):
                raise ValueError("agrupamento de milhar invalido")
        inteira = inteira.replace(milhar, "")
        if not inteira.isdigit():
            raise ValueError("parte inteira invalida")
        return inteira + "." + fracao

    if tem_virgula:
        partes = texto.split(",")
        if len(partes) > 2:
            # varias virgulas: so' pode ser separador de milhar no padrao en-US
            if any(len(p) != 3 for p in partes[1:]) or not partes[0].isdigit():
                raise ValueError("agrupamento invalido")
            return "".join(partes)
        return partes[0] + "." + partes[1] if partes[1] else partes[0]

    if tem_ponto:
        partes = texto.split(".")
        if len(partes) > 2:
            if any(len(p) != 3 for p in partes[1:]):
                raise ValueError("agrupamento de milhar invalido")
            return "".join(partes)
        # um ponto so': 3 digitos depois = milhar (1.000); ate 2 = decimal
        if len(partes[1]) == 3 and len(partes[0]) <= 3:
            return partes[0] + partes[1]
        return texto

    return texto


def parse_decimal(valor):
    """Converte texto em float aceitando 1.234,56, 1234,56, 1234.56 e R$."""
    if valor is None or valor == "":
        raise ValueError("vazio")
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor)
    texto = str(valor).strip()
    texto = re.sub(r"(?i)^r\$\s*", "", texto)
    texto = texto.replace(" ", "").replace("\u00a0", "")
    negativo = texto.startswith("-") or (texto.startswith("(") and texto.endswith(")"))
    texto = texto.strip("()").lstrip("-+")
    texto = _resolver_separadores(texto)
    if not re.match(r"^\d+(\.\d+)?$", texto):
        raise ValueError("nao e' numero")
    numero = float(texto)
    return -numero if negativo else numero


def parse_inteiro(valor):
    """Converte em int, rejeitando decimal com parte fracionaria."""
    numero = parse_decimal(valor)
    if abs(numero - int(numero)) > 1e-9:
        raise ValueError("tem casas decimais")
    return int(numero)


def parse_data(valor):
    """Aceita dd/mm/aaaa, dd/mm/aa, aaaa-mm-dd e datetime do Excel."""
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    if valor is None or str(valor).strip() == "":
        raise ValueError("vazio")
    texto = str(valor).strip().split(" ")[0]
    formatos = ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%y", "%d.%m.%Y")
    for formato in formatos:
        try:
            data = datetime.datetime.strptime(texto, formato)
        except ValueError:
            continue
        if formato == "%d/%m/%y" and data.year > datetime.date.today().year + 1:
            data = data.replace(year=data.year - 100)
        return data.date()
    raise ValueError("data invalida")


def parse_booleano(valor):
    """Converte sim/nao, true/false, 1/0, s/n em bool."""
    if isinstance(valor, bool):
        return valor
    texto = sem_acento(str(valor)).strip().lower()
    if texto in ("sim", "s", "true", "verdadeiro", "1", "x", "yes", "y"):
        return True
    if texto in ("nao", "n", "false", "falso", "0", "", "no"):
        return False
    raise ValueError("booleano invalido")


def validar_email(valor):
    return bool(_EMAIL.match(str(valor).strip()))


def validar_cep(valor):
    return len(somente_digitos(valor)) == 8


def validar_telefone(valor):
    """Telefone brasileiro: 10 digitos (fixo) ou 11 (celular)."""
    digitos = somente_digitos(valor)
    if digitos.startswith("55") and len(digitos) in (12, 13):
        digitos = digitos[2:]
    return len(digitos) in (10, 11)


def validar_placa(valor):
    """Aceita placa antiga (AAA9999) e Mercosul (AAA9A99)."""
    texto = str(valor).strip().upper().replace("-", "")
    return bool(_PLACA_ANTIGA.match(texto) or _PLACA_MERCOSUL.match(texto))


def validar_uf(valor):
    return str(valor).strip().upper() in UFS
