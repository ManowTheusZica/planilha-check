# planilha-check

Valide CSV e XLSX contra um esquema, **sem escrever código**, com as mensagens em português.

O `pandera` e o `great-expectations` validam dados dentro do Python: quem recebe planilha no
trabalho não programa em Python. O `planilha-check` é o contrário — você descreve o que o arquivo
deve ter em um JSON, roda um comando e recebe um relatório que qualquer pessoa entende.

```
REPROVADO — 6 linha(s), 8 erro(s) em 5 linha(s) (16.7% ok)

  linha 3, coluna cpf: CPF invalido  [111.111.111-11]
  linha 3, coluna nascimento: data invalida (use dd/mm/aaaa)  [31/02/1985]
  linha 3, coluna email: e-mail invalido  [bruno@exemplo]
  linha 4, coluna uf: UF invalida  [XX]
  linha 5, coluna cpf: valor repetido (ja' apareceu na linha 2)  [529.982.247-25]
  linha 6, coluna cpf: campo obrigatorio vazio  []
  linha 7, coluna salario: menor que o minimo permitido (0)  [-150,00]
```

## Instalação

```bash
pip install planilha-check            # núcleo, sem dependências
pip install planilha-check             # le .xlsx sem dependencia nenhuma
pip install "planilha-check[yaml]"    # para esquema em .yaml (PyYAML)
```

## Uso

```bash
planilha-check clientes.csv --schema esquema.json --html relatorio.html
```

Códigos de saída: `0` aprovado, `1` reprovado, `2` erro de leitura ou de esquema. Dá para usar
direto em pipeline de CI ou em `.bat` no Windows.

Validando todas as abas de uma planilha:

```bash
planilha-check dados.xlsx --todas-abas --schema esquema.json --html relatorio.html
planilha-check dados.xlsx --listar-abas
```

Abrindo um `.xlsx` com várias abas:

```bash
planilha-check dados.xlsx --aba "Clientes" --schema esquema.json
```

## Esquema

```json
{
  "nome": "cadastro de clientes",
  "permitir_colunas_extras": true,
  "colunas": [
    {"nome": "nome", "tipo": "texto", "obrigatorio": true, "min_len": 3},
    {"nome": "cpf", "tipo": "cpf", "obrigatorio": true, "unico": true},
    {"nome": "nascimento", "tipo": "data", "obrigatorio": true},
    {"nome": "salario", "tipo": "moeda", "minimo": 0},
    {"nome": "uf", "tipo": "uf", "obrigatorio": true},
    {"nome": "email", "tipo": "email"},
    {"nome": "status", "tipo": "texto", "opcoes": ["ativo", "inativo"]}
  ]
}
```

### Tipos disponíveis

| Tipo | Aceita |
|---|---|
| `texto` | qualquer texto; com `min_len`, `max_len` e `regex` opcionais |
| `inteiro` | `1000`, `1.000` |
| `decimal` | `1234,56`, `1.234,56`, `1234.56`, `1,234.56` |
| `moeda` | o mesmo do decimal, com `R$`, parênteses e sinal |
| `data` | `dd/mm/aaaa`, `dd/mm/aa`, `aaaa-mm-dd`, `dd.mm.aaaa` e data do Excel |
| `cpf` | validação real de dígito verificador |
| `cnpj` | idem |
| `cpf_cnpj` | aceita os dois |
| `email`, `uf`, `cep`, `telefone`, `placa` | validação brasileira (placa antiga e Mercosul) |
| `booleano` | `sim/nao`, `s/n`, `true/false`, `1/0` |

### Regras por coluna

- `obrigatorio` — campo vazio vira erro
- `unico` — compara CPF e CNPJ por dígitos, texto sem acento e sem caixa
- `minimo` / `maximo` — faixa numérica
- `min_len` / `max_len` — tamanho do texto
- `opcoes` — lista fechada de valores (aceita `Inativo` para `inativo`)
- `regex` — formato livre para `texto`

Detectando o esquema a partir do próprio arquivo e comparando duas versões:

```bash
planilha-check base.csv --sugerir-esquema --saida-esquema esquema.json
planilha-check base_nova.csv --comparar base_antiga.csv --chave cpf --html mudancas.html
```

## O que ele resolve que dá trabalho na mão

- **Codificação**: detecta UTF-8, UTF-8 com BOM, Windows-1252 e Latin-1 sozinho
- **Separador**: descobre se o CSV usa `;`, `,`, tabulação ou `|`
- **Número brasileiro**: `1.234,56` não vira `1.234` nem `123456`
- **Data impossível**: `31/02` é rejeitada, não convertida em 3 de março
- **Relatório**: HTML autocontido, com contagem por coluna e a linha exata do problema

## API

```python
from planilha_check import carregar, ler, validar

resultado = validar(ler("clientes.csv"), carregar("esquema.json"))
print(resultado.total_erros)
for erro in resultado.erros[:5]:
    print(erro.linha, erro.coluna, erro.mensagem)
```

## Desenvolvimento

```bash
python -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m pytest
```

## Limites conhecidos

- Regras entre colunas: `comparar` (ordem de datas/números), `exigir_se` (obrigatório por condição) e `soma` (total que precisa fechar)
- Todas as abas de um `.xlsx`, com uma seção por aba no relatório
- Relatório HTML sem teto de erros
- Detector de esquema: lê o arquivo e propõe os tipos, com a confiança de cada coluna
- Comparação entre duas versões da planilha (adicionadas, removidas, alteradas)
- Comparação de unicidade normaliza acentos e caixa, mas não corrige erro de digitação
- O relatório HTML guarda os primeiros 2000 erros para não gerar arquivo de 30 MB

## Licença

MIT.
