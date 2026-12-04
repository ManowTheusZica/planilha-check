"""Leitura do esquema (JSON ou YAML) que descreve o arquivo esperado.

Alem das colunas, o esquema aceita 'regras': verificacoes que envolvem mais
de uma coluna, como "a data de saida nao pode ser anterior a de entrada".
"""

from __future__ import annotations

import json
import os

TIPOS = {
    "texto": "texto livre",
    "inteiro": "numero inteiro",
    "decimal": "numero decimal",
    "moeda": "valor em reais",
    "data": "data",
    "cpf": "CPF",
    "cnpj": "CNPJ",
    "cpf_cnpj": "CPF ou CNPJ",
    "email": "e-mail",
    "uf": "UF",
    "cep": "CEP",
    "telefone": "telefone",
    "placa": "placa de veiculo",
    "booleano": "sim/nao",
}

OPERADORES = {
    ">": "maior que",
    ">=": "maior ou igual a",
    "<": "menor que",
    "<=": "menor ou igual a",
    "==": "igual a",
    "!=": "diferente de",
}

TIPOS_REGRA = ("comparar", "exigir_se", "soma")


class ErroEsquema(Exception):
    """Esquema invalido ou ilegivel."""


class Coluna(object):
    """Uma coluna esperada no arquivo."""

    def __init__(self, nome, tipo="texto", obrigatorio=False, unico=False,
                 minimo=None, maximo=None, min_len=None, max_len=None,
                 opcoes=None, regex=None, descricao=None):
        self.nome = nome
        self.tipo = tipo
        self.obrigatorio = bool(obrigatorio)
        self.unico = bool(unico)
        self.minimo = minimo
        self.maximo = maximo
        self.min_len = min_len
        self.max_len = max_len
        self.opcoes = opcoes
        self.regex = regex
        self.descricao = descricao

    def __repr__(self):
        return "Coluna(%r, tipo=%r)" % (self.nome, self.tipo)


class Regra(object):
    """Verificacao que envolve mais de uma coluna.

    comparar: coluna <operador> referencia  (ex.: saida >= entrada)
    exigir_se: coluna passa a ser obrigatoria quando quando_coluna == quando_valor
    soma: soma das colunas 'colunas' deve ser <operador> referencia
    """

    def __init__(self, tipo, coluna=None, operador="==", referencia=None,
                 colunas=None, quando_coluna=None, quando_valor=None,
                 mensagem=None):
        self.tipo = tipo
        self.coluna = coluna
        self.operador = operador
        self.referencia = referencia
        self.colunas = colunas or []
        self.quando_coluna = quando_coluna
        self.quando_valor = quando_valor
        self.mensagem = mensagem

    def descricao(self):
        if self.mensagem:
            return self.mensagem
        if self.tipo == "comparar":
            return "'%s' deve ser %s '%s'" % (
                self.coluna, OPERADORES.get(self.operador, self.operador), self.referencia
            )
        if self.tipo == "exigir_se":
            return "'%s' e' obrigatorio quando '%s' for '%s'" % (
                self.coluna, self.quando_coluna, self.quando_valor
            )
        return "'%s' fora da regra" % (self.referencia or "soma")

    def __repr__(self):
        return "Regra(%r, coluna=%r, operador=%r, referencia=%r)" % (
            self.tipo, self.coluna, self.operador, self.referencia
        )


class Esquema(object):
    """Colunas esperadas para um arquivo, mais as regras entre elas."""

    def __init__(self, colunas, nome=None, permitir_extras=True, regras=None):
        self.colunas = colunas
        self.nome = nome or "arquivo"
        self.permitir_extras = bool(permitir_extras)
        self.regras = regras or []

    @property
    def nomes(self):
        return [c.nome for c in self.colunas]

    def por_nome(self):
        return dict((c.nome, c) for c in self.colunas)

    @classmethod
    def de_dicionario(cls, dados):
        if not isinstance(dados, dict):
            raise ErroEsquema("o esquema precisa ser um objeto com a chave 'colunas'")
        brutas = dados.get("colunas")
        if not brutas:
            raise ErroEsquema("o esquema nao tem 'colunas'")
        colunas = []
        vistos = set()
        for item in brutas:
            if "nome" not in item:
                raise ErroEsquema("toda coluna precisa de 'nome'")
            nome = str(item["nome"])
            if nome in vistos:
                raise ErroEsquema("coluna repetida no esquema: %s" % nome)
            vistos.add(nome)
            tipo = str(item.get("tipo", "texto")).lower()
            if tipo not in TIPOS:
                raise ErroEsquema(
                    "tipo desconhecido em '%s': %s (validos: %s)"
                    % (nome, tipo, ", ".join(sorted(TIPOS)))
                )
            colunas.append(Coluna(
                nome=nome,
                tipo=tipo,
                obrigatorio=item.get("obrigatorio", False),
                unico=item.get("unico", False),
                minimo=item.get("minimo"),
                maximo=item.get("maximo"),
                min_len=item.get("min_len"),
                max_len=item.get("max_len"),
                opcoes=item.get("opcoes"),
                regex=item.get("regex"),
                descricao=item.get("descricao"),
            ))
        regras = cls._ler_regras(dados.get("regras") or [], vistos)
        return cls(
            colunas,
            nome=dados.get("nome"),
            permitir_extras=dados.get("permitir_colunas_extras", True),
            regras=regras,
        )

    @staticmethod
    def _ler_regras(brutas, colunas):
        regras = []
        for posicao, item in enumerate(brutas, start=1):
            if not isinstance(item, dict):
                raise ErroEsquema("a regra %d precisa ser um objeto" % posicao)
            tipo = str(item.get("tipo", "comparar")).lower()
            if tipo not in TIPOS_REGRA:
                raise ErroEsquema(
                    "tipo de regra desconhecido na regra %d: %s (validos: %s)"
                    % (posicao, tipo, ", ".join(TIPOS_REGRA))
                )
            coluna = item.get("coluna")
            referencia = item.get("referencia")
            if tipo in ("comparar", "soma") and not referencia:
                raise ErroEsquema("a regra %d precisa de 'referencia'" % posicao)
            if tipo == "comparar" and not coluna:
                raise ErroEsquema("a regra %d precisa de 'coluna'" % posicao)
            if tipo == "exigir_se":
                if not coluna or not item.get("quando"):
                    raise ErroEsquema(
                        "a regra %d precisa de 'coluna' e 'quando'" % posicao
                    )
            operador = str(item.get("operador", "==")).strip()
            if tipo in ("comparar", "soma") and operador not in OPERADORES:
                raise ErroEsquema(
                    "operador invalido na regra %d: %s (validos: %s)"
                    % (posicao, operador, ", ".join(sorted(OPERADORES)))
                )
            quando = item.get("quando") or {}
            quando_coluna = quando.get("coluna")
            quando_valor = quando.get("valor")

            envolvidas = [c for c in [coluna, referencia, quando_coluna] if c]
            envolvidas += [c for c in (item.get("colunas") or []) if c]
            for nome in envolvidas:
                if colunas and nome not in colunas:
                    raise ErroEsquema(
                        "a regra %d cita a coluna '%s', que nao esta no esquema"
                        % (posicao, nome)
                    )

            regras.append(Regra(
                tipo=tipo,
                coluna=coluna,
                operador=operador,
                referencia=referencia,
                colunas=[str(c) for c in (item.get("colunas") or [])],
                quando_coluna=quando_coluna,
                quando_valor=quando_valor,
                mensagem=item.get("mensagem"),
            ))
        return regras


def carregar(caminho):
    """Carrega o esquema de um arquivo .json ou .yaml/.yml."""
    if not os.path.exists(caminho):
        raise ErroEsquema("esquema nao encontrado: %s" % caminho)
    with open(caminho, "r", encoding="utf-8") as arquivo:
        texto = arquivo.read()
    extensao = os.path.splitext(caminho)[1].lower()
    if extensao in (".yaml", ".yml"):
        dados = _carregar_yaml(texto)
    else:
        try:
            dados = json.loads(texto)
        except ValueError as erro:
            raise ErroEsquema("JSON invalido em %s: %s" % (caminho, erro))
    return Esquema.de_dicionario(dados)


def de_texto(texto):
    """Carrega o esquema direto de uma string JSON (usado no navegador)."""
    try:
        dados = json.loads(texto)
    except ValueError as erro:
        raise ErroEsquema("JSON invalido: %s" % erro)
    return Esquema.de_dicionario(dados)


def _carregar_yaml(texto):
    """YAML precisa do pacote pyyaml, que e' opcional."""
    try:
        import yaml
    except ImportError:
        raise ErroEsquema(
            "para usar esquema .yaml instale o extra: pip install planilha-check[yaml]"
        )
    return yaml.safe_load(texto)
