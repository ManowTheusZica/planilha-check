/* planilha-check no navegador: roda o pacote Python real via Pyodide. */

const MODELO = {
  nome: "cadastro de clientes",
  permitir_colunas_extras: true,
  colunas: [
    { nome: "nome", tipo: "texto", obrigatorio: true, min_len: 3, max_len: 80 },
    { nome: "cpf", tipo: "cpf", obrigatorio: true, unico: true },
    { nome: "nascimento", tipo: "data", obrigatorio: true },
    { nome: "salario", tipo: "moeda", minimo: 0 },
    { nome: "uf", tipo: "uf", obrigatorio: true },
    { nome: "email", tipo: "email", obrigatorio: true },
    { nome: "status", tipo: "texto", obrigatorio: true, opcoes: ["ativo", "inativo"] }
  ]
};

const ARQUIVOS_PACOTE = ["__init__.py", "valores.py", "esquema.py", "leitores.py", "validacao.py", "relatorio.py"];

let pyodide = null;
let arquivo = null;
let ultimoResultado = null;
let ultimoHtml = null;
let xlsxPronto = false;

const $ = (id) => document.getElementById(id);

function estado(texto, ehErro) {
  const el = $("estado");
  el.textContent = texto;
  el.classList.toggle("erro", Boolean(ehErro));
}

async function iniciar() {
  try {
    estado("baixando o Python (uns 10 MB, só na primeira vez)…");
    pyodide = await loadPyodide({
      indexURL: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/"
    });

    estado("preparando o pacote…");
    await pyodide.runPythonAsync(`
import os, sys
os.makedirs('/home/pyodide/pc/planilha_check', exist_ok=True)
if '/home/pyodide/pc' not in sys.path:
    sys.path.insert(0, '/home/pyodide/pc')
`);

    for (const nome of ARQUIVOS_PACOTE) {
      const resposta = await fetch("pkg/" + nome, { cache: "no-cache" });
      if (!resposta.ok) throw new Error("falhou baixando " + nome);
      const codigo = await resposta.text();
      pyodide.FS.writeFile("/home/pyodide/pc/planilha_check/" + nome, codigo, { encoding: "utf8" });
    }

    await pyodide.runPythonAsync(`
import json
from planilha_check import leitores, esquema as _esquema, validacao, relatorio

def _validar(caminho, texto_esquema):
    with open('/tmp/esquema.json', 'w', encoding='utf-8') as f:
        f.write(texto_esquema)
    esquema_carregado = _esquema.carregar('/tmp/esquema.json')
    tabela = leitores.ler(caminho)
    resultado = validacao.validar(tabela, esquema_carregado)
    return json.dumps(resultado.como_dicionario(), ensure_ascii=False)

def _html(caminho, texto_esquema):
    with open('/tmp/esquema.json', 'w', encoding='utf-8') as f:
        f.write(texto_esquema)
    esquema_carregado = _esquema.carregar('/tmp/esquema.json')
    tabela = leitores.ler(caminho)
    resultado = validacao.validar(tabela, esquema_carregado)
    relatorio.gerar_html(resultado, '/tmp/relatorio.html')
    with open('/tmp/relatorio.html', 'r', encoding='utf-8') as f:
        return f.read()
`);

    estado("pronto. escolha um arquivo.");
    $("rodar").disabled = !arquivo;
  } catch (erro) {
    estado("não consegui iniciar o Python: " + erro.message, true);
    console.error(erro);
  }
}

function usarArquivo(nome, bytes) {
  arquivo = { nome: nome, bytes: bytes };
  $("nome").textContent = nome;
  $("info").classList.add("on");
  const kb = (bytes.length / 1024).toFixed(1);
  $("tam").textContent = kb + " KB";
  $("linhas").textContent = "";
  $("rodar").disabled = !(pyodide && arquivo);
  $("resultado").classList.remove("on");
}

function tratarSolta(elemento) {
  elemento.addEventListener("click", () => $("campo").click());
  elemento.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("campo").click(); }
  });
  ["dragenter", "dragover"].forEach((tipo) =>
    elemento.addEventListener(tipo, (e) => { e.preventDefault(); elemento.classList.add("ativo"); }));
  ["dragleave", "drop"].forEach((tipo) =>
    elemento.addEventListener(tipo, (e) => { e.preventDefault(); elemento.classList.remove("ativo"); }));
  elemento.addEventListener("drop", async (e) => {
    const item = e.dataTransfer.files[0];
    if (item) await carregarArquivo(item);
  });
}

async function carregarArquivo(f) {
  const bytes = new Uint8Array(await f.arrayBuffer());
  usarArquivo(f.name, bytes);
  return bytes;
}

async function garantirXlsx() {
  if (xlsxPronto) return;
  estado("instalando suporte a XLSX (openpyxl)…");
  await pyodide.loadPackage("micropip");
  const micropip = pyodide.pyimport("micropip");
  await micropip.install("openpyxl");
  xlsxPronto = true;
}

async function validar() {
  if (!pyodide || !arquivo) return;
  $("rodar").disabled = true;
  estado("validando…");
  try {
    let textoEsquema = $("esquema").value;
    try { JSON.parse(textoEsquema); }
    catch (e) { throw new Error("o esquema não é um JSON válido: " + e.message); }

    const extensao = arquivo.nome.toLowerCase().split(".").pop();
    const caminho = "/tmp/dados." + (extensao === "xlsx" ? "xlsx" : "csv");
    if (extensao === "xlsx") await garantirXlsx();
    pyodide.FS.writeFile(caminho, arquivo.bytes);

    const saida = await pyodide.runPythonAsync(
      "_validar(" + JSON.stringify(caminho) + ", " + JSON.stringify(textoEsquema) + ")"
    );
    ultimoResultado = JSON.parse(saida);
    ultimoHtml = await pyodide.runPythonAsync(
      "_html(" + JSON.stringify(caminho) + ", " + JSON.stringify(textoEsquema) + ")"
    );
    desenhar(ultimoResultado);
    estado("validação concluída — " + ultimoResultado.total_linhas + " linha(s) lidas.");
  } catch (erro) {
    estado("erro: " + erro.message, true);
    console.error(erro);
  } finally {
    $("rodar").disabled = false;
  }
}

function desenhar(dados) {
  const caixa = $("resultado");
  caixa.classList.add("on");

  const veredito = $("veredito");
  const aprovado = dados.aprovado;
  veredito.className = "veredito " + (aprovado ? "ok" : "ruim");
  veredito.textContent = aprovado ? "aprovado · nenhum erro" :
    dados.total_erros + (dados.total_erros === 1 ? " erro encontrado" : " erros encontrados");

  $("cartoes").innerHTML = [
    ["linhas", dados.total_linhas],
    ["linhas ok", dados.linhas_ok],
    ["com erro", dados.linhas_com_erro],
    ["taxa ok", dados.taxa_ok.toFixed(1) + "%"]
  ].map(([rotulo, valor]) =>
    '<div class="cartao"><div class="rotulo">' + rotulo + '</div><div class="valor">' + valor + "</div></div>"
  ).join("");

  const porColuna = dados.erros_por_coluna || [];
  if (porColuna.length) {
    const maior = Math.max(...porColuna.map((c) => c.erros));
    $("barras").innerHTML = porColuna.map((c) => {
      const largura = (100 * c.erros / maior).toFixed(1);
      return '<div class="barra"><span class="nome">' + escapar(c.coluna) + "</span>" +
        '<span class="trilho"><span class="cheio" style="width:' + largura + '%"></span></span>' +
        '<span class="num">' + c.erros + "</span></div>";
    }).join("");
  } else {
    $("barras").innerHTML = "";
  }

  const erros = dados.erros || [];
  const corpo = $("tabela").querySelector("tbody");
  if (!erros.length) {
    corpo.innerHTML = '<tr><td colspan="4" style="text-align:center;color:#6b7280;padding:22px">' +
      "Nenhum erro. O arquivo atende ao esquema.</td></tr>";
  } else {
    corpo.innerHTML = erros.slice(0, 400).map((e) =>
      "<tr><td class='n'>" + e.linha + "</td><td class='m'>" + escapar(e.coluna) +
      "</td><td class='m'>" + (e.valor === "" ? '<span style="color:#9ca3af;font-style:italic">(vazio)</span>' : escapar(e.valor)) + "</td><td>" + escapar(e.mensagem) + "</td></tr>"
    ).join("") + (erros.length > 400
      ? '<tr><td colspan="4" style="color:#6b7280">Mostrando 400 de ' + erros.length + " erros. Baixe o HTML para ver todos.</td></tr>"
      : "");
  }
}

function escapar(texto) {
  return String(texto == null ? "" : texto)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function baixar(nome, conteudo, tipo) {
  const blob = new Blob([conteudo], { type: tipo });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = nome;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(() => URL.revokeObjectURL(link.href), 4000);
}

document.addEventListener("DOMContentLoaded", () => {
  $("esquema").value = JSON.stringify(MODELO, null, 2);
  tratarSolta($("solta"));

  $("campo").addEventListener("change", async (e) => {
    if (e.target.files[0]) await carregarArquivo(e.target.files[0]);
  });

  $("exemplo").addEventListener("click", async () => {
    const resposta = await fetch("exemplos/clientes.csv", { cache: "no-cache" });
    const texto = await resposta.text();
    usarArquivo("clientes.csv", new TextEncoder().encode(texto));
  });

  $("modelo").addEventListener("click", () => {
    $("esquema").value = JSON.stringify(MODELO, null, 2);
  });

  $("rodar").addEventListener("click", validar);

  $("baixarhtml").addEventListener("click", () => {
    if (ultimoHtml) baixar("relatorio.html", ultimoHtml, "text/html;charset=utf-8");
  });

  $("baixarjson").addEventListener("click", () => {
    if (ultimoResultado) baixar("resultado.json", JSON.stringify(ultimoResultado, null, 2), "application/json");
  });

  $("copiarcli").addEventListener("click", async () => {
    const comando = "planilha-check " + (arquivo ? arquivo.nome : "dados.csv") + " --schema esquema.json --html relatorio.html";
    try {
      await navigator.clipboard.writeText(comando);
      estado("comando copiado: " + comando);
    } catch (e) {
      estado("copie manualmente: " + comando);
    }
  });

  iniciar();
});
