"""Sugere um esquema a partir do proprio arquivo.

A ideia: ninguem quer digitar oito colunas na mao. O detector olha os valores
de cada coluna e escolhe o tipo que mais combina, usando os mesmos validadores
da validacao (entao o que ele sugere e' o que ele aceita depois).
"""

from __future__ import annotations

from . import valores

# ordem importa: o primeiro tipo que passar em quase todos os valores ganha
TIPOS_DETECTAVEIS = (
    "cpf",
    "cnpj",
    "cpf_cnpj",
    "email",
    "data",
    "uf",
    "cep",
    "placa",
    "telefone",
    "booleano",
    "moeda",
    "inteiro",
    "decimal",
)


def _valido(tipo, texto):
    texto = str(texto)
    if tipo == "cep":
        # evita confundir data (01/02/1990) com CEP de 8 digitos
        if "/" in texto or "." in texto and len(texto) < 9:
            return False
    try:
        if tipo == "cpf":
            return valores.validar_cpf(texto)
        if tipo == "cnpj":
            return valores.validar_cnpj(texto)
        if tipo == "cpf_cnpj":
            return valores.validar_cpf(texto) or valores.validar_cnpj(texto)
        if tipo == "email":
            return valores.validar_email(texto)
        if tipo == "uf":
            return valores.validar_uf(texto)
        if tipo == "cep":
            return valores.validar_cep(texto)
        if tipo == "placa":
            return valores.validar_placa(texto)
        if tipo == "telefone":
            if "/" in texto:
                return False
            return valores.validar_telefone(texto)
        if tipo == "data":
            valores.parse_data(texto)
            return True
        if tipo == "booleano":
            valores.parse_booleano(texto)
            return True
        if tipo == "moeda":
            numero = valores.parse_decimal(texto)
            return numero is not None and ("," in texto or "R$" in texto.upper()
                                           or "." in texto)
        if tipo == "inteiro":
            # codigo com zero a esquerda (000123, 0100) e' texto, nao numero
            if len(texto) > 1 and texto.startswith("0") and texto[1].isdigit():
                return False
            valores.parse_inteiro(texto)
            return True
        if tipo == "decimal":
            valores.parse_decimal(texto)
            return True
    except (ValueError, TypeError):
        return False
    return False


def _classificar_coluna(valores_coluna):
    """Devolve (tipo, confianca, preenchida, distintos)."""
    valores_coluna = [str(v).strip() for v in valores_coluna]
    preenchidos = [v for v in valores_coluna if v]
    if not preenchidos:
        return "texto", 0.0, 0, 0

    total = len(preenchidos)
    melhor_tipo, melhor_nota = "texto", 0.0
    for tipo in TIPOS_DETECTAVEIS:
        acertos = sum(1 for v in preenchidos if _valido(tipo, v))
        nota = float(acertos) / total
        if nota > melhor_nota:
            melhor_tipo, melhor_nota = tipo, nota
            if nota == 1.0:
                break

    # planilha de verdade tem sujeira: 3 de 4 valores validos ja e' sinal claro
    if melhor_nota < 0.6:
        melhor_tipo = "texto"
        melhor_nota = 1.0 - melhor_nota if melhor_nota else 1.0

    distintos = len(set(valores.sem_acento(v).lower() for v in preenchidos))
    return melhor_tipo, round(melhor_nota, 3), total, distintos


def sugerir_esquema(tabela, amostra=300, nome=None):
    """Monta um esquema (dicionario pronto para JSON) a partir da tabela."""
    colunas = []
    for posicao, titulo in enumerate(tabela.cabecalho):
        nome_coluna = str(titulo).strip() or "coluna_%d" % (posicao + 1)
        recorte = []
        for linha in tabela.linhas[:amostra]:
            recorte.append(linha[posicao] if posicao < len(linha) else "")
        tipo, confianca, preenchidos, distintos = _classificar_coluna(recorte)
        coluna = {
            "nome": nome_coluna,
            "tipo": tipo,
            "confianca": confianca,
        }
        if preenchidos and preenchidos == len(recorte):
            coluna["obrigatorio"] = True
        parece_codigo = tipo in ("cpf", "cnpj", "cpf_cnpj", "inteiro") or all(
            " " not in str(v).strip() for v in recorte if str(v).strip()
        )
        if distintos and distintos == preenchidos and preenchidos > 1 and parece_codigo:
            coluna["unico"] = True
        if tipo == "texto":
            tamanhos = [len(v) for v in recorte if str(v).strip()]
            if tamanhos and max(tamanhos) <= 60:
                coluna["max_len"] = max(tamanhos)
        colunas.append(coluna)

    # tira o campo de confianca do esquema final, mas devolve separado
    esquema = {
        "nome": nome or tabela.aba or "arquivo",
        "permitir_colunas_extras": True,
        "colunas": [
            dict((chave, valor) for chave, valor in coluna.items() if chave != "confianca")
            for coluna in colunas
        ],
    }
    detalhes = [
        {"coluna": coluna["nome"], "tipo": coluna["tipo"], "confianca": coluna["confianca"]}
        for coluna in colunas
    ]
    return esquema, detalhes


def relatorio_sugestao(detalhes):
    """Texto curto para o terminal."""
    linhas = []
    for item in detalhes:
        linhas.append("  %-24s %-10s %.0f%%" % (
            item["coluna"], item["tipo"], item["confianca"] * 100))
    return "\n".join(linhas)
