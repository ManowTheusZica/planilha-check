"""Leitura do esquema (JSON ou YAML) que descreve as colunas esperadas."""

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


class Esquema(object):
    """Conjunto de colunas esperadas para um arquivo."""

    def __init__(self, colunas, nome=None, permitir_extras=True):
        self.colunas = colunas
        self.nome = nome or "arquivo"
        self.permitir_extras = bool(permitir_extras)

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
        return cls(
            colunas,
            nome=dados.get("nome"),
            permitir_extras=dados.get("permitir_colunas_extras", True),
        )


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


def _carregar_yaml(texto):
    """YAML precisa do pacote pyyaml, que e' opcional."""
    try:
        import yaml
    except ImportError:
        raise ErroEsquema(
            "para usar esquema .yaml instale o extra: pip install planilha-check[yaml]"
        )
    return yaml.safe_load(texto)
