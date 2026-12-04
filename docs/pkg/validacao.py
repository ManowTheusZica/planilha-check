"""Motor de validacao: compara as linhas do arquivo com o esquema."""

from __future__ import annotations

import re

from . import valores
from .esquema import TIPOS


_MENSAGEM_TIPO = {
    "inteiro": "não é um número inteiro válido",
    "decimal": "não é um número válido",
    "moeda": "não é um valor em reais válido",
    "data": "data inválida (use dd/mm/aaaa)",
    "booleano": "não é sim/não válido",
}


class Erro(object):
    """Um problema encontrado em uma celula."""

    def __init__(self, linha, coluna, valor, mensagem):
        self.linha = linha
        self.coluna = coluna
        self.valor = valor
        self.mensagem = mensagem

    def como_dicionario(self):
        return {
            "linha": self.linha,
            "coluna": self.coluna,
            "valor": "" if self.valor is None else str(self.valor),
            "mensagem": self.mensagem,
        }

    def __repr__(self):
        return "Erro(linha=%d, coluna=%r, %s)" % (self.linha, self.coluna, self.mensagem)


class Resultado(object):
    """Resumo da validacao de um arquivo."""

    def __init__(self, esquema, tabela, erros, colunas_faltando, colunas_extras):
        self.esquema = esquema
        self.tabela = tabela
        self.erros = erros
        self.colunas_faltando = colunas_faltando
        self.colunas_extras = colunas_extras

    @property
    def total_linhas(self):
        return len(self.tabela)

    @property
    def total_erros(self):
        return len(self.erros)

    @property
    def linhas_com_erro(self):
        return len(set(e.linha for e in self.erros))

    @property
    def linhas_ok(self):
        return self.total_linhas - self.linhas_com_erro

    @property
    def aprovado(self):
        return self.total_erros == 0 and not self.colunas_faltando

    @property
    def taxa_ok(self):
        if not self.total_linhas:
            return 0.0
        return 100.0 * self.linhas_ok / self.total_linhas

    def erros_por_coluna(self):
        contagem = {}
        for erro in self.erros:
            contagem[erro.coluna] = contagem.get(erro.coluna, 0) + 1
        return sorted(contagem.items(), key=lambda par: (-par[1], par[0]))

    def como_dicionario(self):
        return {
            "arquivo": self.tabela.aba or "csv",
            "aprovado": self.aprovado,
            "total_linhas": self.total_linhas,
            "linhas_ok": self.linhas_ok,
            "linhas_com_erro": self.linhas_com_erro,
            "total_erros": self.total_erros,
            "taxa_ok": round(self.taxa_ok, 2),
            "colunas_faltando": self.colunas_faltando,
            "colunas_extras": self.colunas_extras,
            "erros_por_coluna": [
                {"coluna": c, "erros": n} for c, n in self.erros_por_coluna()
            ],
            "erros": [e.como_dicionario() for e in self.erros],
        }


def _validar_tipo(coluna, valor):
    """Valida e devolve (ok, mensagem)."""
    tipo = coluna.tipo
    texto = valores.limpar_texto(valor)
    if tipo == "texto":
        if coluna.min_len is not None and len(str(texto)) < int(coluna.min_len):
            return False, "menor que o mínimo de %s caracteres" % coluna.min_len
        if coluna.max_len is not None and len(str(texto)) > int(coluna.max_len):
            return False, "maior que o máximo de %s caracteres" % coluna.max_len
        if coluna.regex and not re.match(coluna.regex, str(texto)):
            return False, "não segue o formato esperado (%s)" % coluna.regex
        return True, ""

    try:
        if tipo in ("inteiro", "decimal", "moeda"):
            numero = valores.parse_inteiro(texto) if tipo == "inteiro" else valores.parse_decimal(texto)
            if coluna.minimo is not None and numero < float(coluna.minimo):
                return False, "menor que o mínimo permitido (%s)" % coluna.minimo
            if coluna.maximo is not None and numero > float(coluna.maximo):
                return False, "maior que o máximo permitido (%s)" % coluna.maximo
            return True, ""
        if tipo == "data":
            valores.parse_data(texto)
            return True, ""
        if tipo == "booleano":
            valores.parse_booleano(texto)
            return True, ""
    except ValueError:
        return False, _MENSAGEM_TIPO.get(tipo, "valor inválido")

    if tipo == "cpf" and not valores.validar_cpf(texto):
        return False, "CPF inválido"
    if tipo == "cnpj" and not valores.validar_cnpj(texto):
        return False, "CNPJ inválido"
    if tipo == "cpf_cnpj" and not (valores.validar_cpf(texto) or valores.validar_cnpj(texto)):
        return False, "CPF ou CNPJ inválido"
    if tipo == "email" and not valores.validar_email(texto):
        return False, "e-mail inválido"
    if tipo == "uf" and not valores.validar_uf(texto):
        return False, "UF inválida"
    if tipo == "cep" and not valores.validar_cep(texto):
        return False, "CEP inválido"
    if tipo == "telefone" and not valores.validar_telefone(texto):
        return False, "telefone inválido"
    if tipo == "placa" and not valores.validar_placa(texto):
        return False, "placa inválida"

    if coluna.opcoes:
        permitidos = [valores.sem_acento(o).lower() for o in coluna.opcoes]
        if valores.sem_acento(str(texto)).lower() not in permitidos:
            return False, "valor fora da lista permitida (%s)" % ", ".join(map(str, coluna.opcoes))
    return True, ""


def validar(tabela, esquema):
    """Valida a tabela inteira contra o esquema e devolve um Resultado."""
    erros = []
    por_nome = esquema.por_nome()

    faltando = [nome for nome in esquema.nomes if nome not in tabela.cabecalho]
    extras = [nome for nome in tabela.cabecalho if nome not in por_nome]
    if not esquema.permitir_extras:
        extras = extras  # continuam listadas como aviso

    indice = {}
    for nome in esquema.nomes:
        if nome in tabela.cabecalho:
            indice[nome] = tabela.cabecalho.index(nome)

    vistos = {}
    for numero, linha in enumerate(tabela.linhas, start=2):
        for nome, coluna in por_nome.items():
            if nome not in indice:
                continue
            posicao = indice[nome]
            bruto = linha[posicao] if posicao < len(linha) else ""
            texto = valores.limpar_texto(bruto)

            if texto == "":
                if coluna.obrigatorio:
                    erros.append(Erro(numero, nome, bruto, "campo obrigatório vazio"))
                continue

            ok, mensagem = _validar_tipo(coluna, bruto)
            if not ok:
                erros.append(Erro(numero, nome, bruto, mensagem))
                continue

            if coluna.unico:
                chave = valores.somente_digitos(texto) or valores.sem_acento(str(texto)).lower()
                if chave in vistos:
                    erros.append(Erro(
                        numero, nome, bruto,
                        "valor repetido (apareceu primeiro na linha %d)" % vistos[chave],
                    ))
                else:
                    vistos[chave] = numero

    return Resultado(esquema, tabela, erros, faltando, extras)
