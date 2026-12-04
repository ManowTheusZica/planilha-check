"""Motor de validacao: compara as linhas do arquivo com o esquema."""

from __future__ import annotations

import re

from . import valores


_MENSAGEM_TIPO = {
    "inteiro": "não é um número inteiro válido",
    "decimal": "não é um número válido",
    "moeda": "não é um valor em reais válido",
    "data": "data inválida (use dd/mm/aaaa)",
    "booleano": "não é sim/não válido",
}


class Erro(object):
    """Um problema encontrado em uma celula (ou entre colunas)."""

    def __init__(self, linha, coluna, valor, mensagem, regra=None):
        self.linha = linha
        self.coluna = coluna
        self.valor = valor
        self.mensagem = mensagem
        self.regra = regra

    def como_dicionario(self):
        dados = {
            "linha": self.linha,
            "coluna": self.coluna,
            "valor": "" if self.valor is None else str(self.valor),
            "mensagem": self.mensagem,
        }
        if self.regra:
            dados["regra"] = self.regra
        return dados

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


# ---------------------------------------------------------- regras entre colunas

def _numero(texto):
    try:
        return valores.parse_decimal(texto)
    except ValueError:
        return None


def _comparar(a, b):
    """Compara duas celulas: numero, depois data, depois texto. None se falhar."""
    numero_a, numero_b = _numero(a), _numero(b)
    if numero_a is not None and numero_b is not None:
        return (numero_a > numero_b) - (numero_a < numero_b)
    try:
        data_a, data_b = valores.parse_data(a), valores.parse_data(b)
        return (data_a > data_b) - (data_a < data_b)
    except ValueError:
        pass
    texto_a = valores.sem_acento(str(a)).strip().lower()
    texto_b = valores.sem_acento(str(b)).strip().lower()
    if texto_a == texto_b:
        return 0
    return 1 if texto_a > texto_b else -1


def _testar_operador(comparacao, operador):
    """Testa a comparacao (-1, 0, 1) contra o operador do esquema."""
    if operador == ">":
        return comparacao > 0
    if operador == ">=":
        return comparacao >= 0
    if operador == "<":
        return comparacao < 0
    if operador == "<=":
        return comparacao <= 0
    if operador == "==":
        return comparacao == 0
    return comparacao != 0


def _aplicar_regras(regra, valores_linha, numero):
    """Devolve uma lista de Erro (vazia quando a regra passa)."""
    if regra.tipo == "exigir_se":
        atual = valores.limpar_texto(valores_linha.get(regra.quando_coluna, ""))
        gatilho = str(regra.quando_valor)
        if valores.sem_acento(atual).lower() != valores.sem_acento(gatilho).lower():
            return []
        if valores.limpar_texto(valores_linha.get(regra.coluna, "")) != "":
            return []
        return [Erro(numero, regra.coluna, "",
                     "campo obrigatório quando '%s' é '%s'" % (regra.quando_coluna, gatilho),
                     regra=regra.tipo)]

    if regra.tipo == "comparar":
        esquerda = valores.limpar_texto(valores_linha.get(regra.coluna, ""))
        direita = valores.limpar_texto(valores_linha.get(regra.referencia, ""))
        if esquerda == "" or direita == "":
            return []
        comparacao = _comparar(esquerda, direita)
        if _testar_operador(comparacao, regra.operador):
            return []
        mensagem = regra.mensagem or (
            "'%s' deve ser %s '%s'"
            % (regra.coluna, _nome_operador(regra.operador), regra.referencia)
        )
        return [Erro(numero, regra.coluna, esquerda, mensagem, regra=regra.tipo)]

    if regra.tipo == "soma":
        total = 0.0
        for nome in regra.colunas:
            bruto = valores.limpar_texto(valores_linha.get(nome, ""))
            if bruto == "":
                return []
            numero_campo = _numero(bruto)
            if numero_campo is None:
                return [Erro(numero, nome, bruto,
                             "não é um número, então a soma não pode ser conferida",
                             regra="soma")]
            total += numero_campo
        referencia = valores.limpar_texto(valores_linha.get(regra.referencia, ""))
        if referencia == "":
            return []
        esperado = _numero(referencia)
        if esperado is None:
            return [Erro(numero, regra.referencia, referencia,
                         "não é um número, então a soma não pode ser conferida",
                         regra="soma")]
        comparacao = (total > esperado) - (total < esperado)
        if _testar_operador(comparacao, regra.operador):
            return []
        mensagem = regra.mensagem or (
            "a soma de %s (%s) deve ser %s '%s' (%s)"
            % (", ".join(regra.colunas), _formatar_numero(total),
               _nome_operador(regra.operador), regra.referencia, referencia)
        )
        return [Erro(numero, regra.referencia, referencia, mensagem, regra="soma")]

    return []


def _nome_operador(operador):
    return {
        ">": "maior que",
        ">=": "maior ou igual a",
        "<": "menor que",
        "<=": "menor ou igual a",
        "==": "igual a",
        "!=": "diferente de",
    }.get(operador, operador)


def _formatar_numero(numero):
    texto = ("%.2f" % numero).rstrip("0").rstrip(".")
    return texto.replace(".", ",")


def validar(tabela, esquema):
    """Valida a tabela inteira contra o esquema e devolve um Resultado."""
    erros = []
    por_nome = esquema.por_nome()

    faltando = [nome for nome in esquema.nomes if nome not in tabela.cabecalho]
    extras = [nome for nome in tabela.cabecalho if nome not in por_nome]

    indice = {}
    for nome in esquema.nomes:
        if nome in tabela.cabecalho:
            indice[nome] = tabela.cabecalho.index(nome)

    vistos = {}
    for numero, linha in enumerate(tabela.linhas, start=2):
        valores_linha = {}
        for nome, posicao in indice.items():
            valores_linha[nome] = linha[posicao] if posicao < len(linha) else ""

        for nome, coluna in por_nome.items():
            if nome not in indice:
                continue
            bruto = valores_linha[nome]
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

        for regra in esquema.regras:
            erros.extend(_aplicar_regras(regra, valores_linha, numero))

    return Resultado(esquema, tabela, erros, faltando, extras)
