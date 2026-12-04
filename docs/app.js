/* planilha-check — demo no navegador rodando o pacote Python real (Pyodide). */

const TIPOS = ["texto", "inteiro", "decimal", "moeda", "data", "cpf", "cnpj",
  "cpf_cnpj", "email", "uf", "cep", "telefone", "placa", "booleano"];

const MODELO = {
  nome: "cadastro de clientes",
  permitir_colunas_extras: true,
  colunas: [
    { nome: "nome", tipo: "texto", obrigatorio: true, min_len: 3 },
    { nome: "cpf", tipo: "cpf", obrigatorio: true, unico: true },
    { nome: "nascimento", tipo: "data", obrigatorio: true },
    { nome: "salario", tipo: "moeda", minimo: 0 },
    { nome: "uf", tipo: "uf", obrigatorio: true },
    { nome: "email", tipo: "email", obrigatorio: true },
    { nome: "status", tipo: "texto", obrigatorio: true, opcoes: ["ativo", "inativo"] }
  ],
  regras: [
    { tipo: "exigir_se", coluna: "email", quando: { coluna: "status", valor: "ativo" } }
  ]
};

const MODELO_PEDIDOS = {
  nome: "controle de pedidos",
  permitir_colunas_extras: true,
  colunas: [
    { nome: "pedido", tipo: "texto", obrigatorio: true, unico: true },
    { nome: "entrada", tipo: "data", obrigatorio: true },
    { nome: "saida", tipo: "data", obrigatorio: true },
    { nome: "status", tipo: "texto", obrigatorio: true, opcoes: ["aberto", "fechado"] },
    { nome: "motivo", tipo: "texto" },
    { nome: "base", tipo: "moeda", minimo: 0 },
    { nome: "extra", tipo: "moeda", minimo: 0 },
    { nome: "total", tipo: "moeda", minimo: 0 }
  ],
  regras: [
    { tipo: "comparar", coluna: "saida", operador: ">=", referencia: "entrada" },
    { tipo: "exigir_se", coluna: "motivo", quando: { coluna: "status", valor: "fechado" } },
    { tipo: "soma", colunas: ["base", "extra"], operador: "==", referencia: "total" }
  ]
};

const PACOTE = ["__init__.py", "valores.py", "esquema.py", "leitores.py", "validacao.py", "relatorio.py"];
const PAGINA = 300;

let pyodide = null;
let arquivo = null;
let ultimoResultado = null;
let ultimoHtml = null;
let modeloAtual = MODELO;
let colunasForm = MODELO.colunas.map(function (c) { return Object.assign({}, c); });
let visiveis = PAGINA;

function $(id) { return document.getElementById(id); }

/* ---------------- tema ---------------- */
function aplicarTema(nome) {
  document.documentElement.setAttribute("data-tema", nome);
  $("tema").textContent = nome === "escuro" ? "☀" : "◐";
  try { localStorage.setItem("pc-tema", nome); } catch (e) { /* modo privado */ }
}

function iniciarTema() {
  var salvo = null;
  try { salvo = localStorage.getItem("pc-tema"); } catch (e) { /* ignorar */ }
  var prefere = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  aplicarTema(salvo || (prefere ? "escuro" : "claro"));
  $("tema").addEventListener("click", function () {
    aplicarTema(document.documentElement.getAttribute("data-tema") === "escuro" ? "claro" : "escuro");
  });
}

/* ---------------- status ---------------- */
function estado(texto, ruim) {
  var el = $("estado");
  el.innerHTML = '<span class="pulso"></span>' + escapar(texto);
  el.classList.toggle("ruim", Boolean(ruim));
}

/* ---------------- formulario de esquema ---------------- */
function desenharFormulario() {
  var caixa = $("colunas");
  caixa.innerHTML = "";
  colunasForm.forEach(function (coluna, indice) {
    var linha = document.createElement("div");
    linha.className = "linha-col";

    var nome = document.createElement("input");
    nome.type = "text";
    nome.value = coluna.nome || "";
    nome.placeholder = "nome da coluna";
    nome.setAttribute("aria-label", "nome da coluna " + (indice + 1));
    nome.addEventListener("input", function () { coluna.nome = nome.value.trim(); sincronizarJson(); });

    var tipo = document.createElement("select");
    tipo.setAttribute("aria-label", "tipo da coluna " + (indice + 1));
    TIPOS.forEach(function (t) {
      var opcao = document.createElement("option");
      opcao.value = t;
      opcao.textContent = t;
      if (t === coluna.tipo) opcao.selected = true;
      tipo.appendChild(opcao);
    });
    tipo.addEventListener("change", function () { coluna.tipo = tipo.value; sincronizarJson(); });

    linha.appendChild(nome);
    linha.appendChild(tipo);
    linha.appendChild(criarCheck("obrig.", coluna.obrigatorio, function (valor) {
      coluna.obrigatorio = valor; sincronizarJson();
    }));
    linha.appendChild(criarCheck("único", coluna.unico, function (valor) {
      coluna.unico = valor; sincronizarJson();
    }));

    var apagar = document.createElement("button");
    apagar.type = "button";
    apagar.className = "apagar";
    apagar.textContent = "×";
    apagar.title = "remover coluna";
    apagar.addEventListener("click", function () {
      colunasForm.splice(indice, 1);
      desenharFormulario();
      sincronizarJson();
    });
    linha.appendChild(apagar);

    caixa.appendChild(linha);
  });
}

function criarCheck(rotulo, marcado, aoMudar) {
  var etiqueta = document.createElement("label");
  etiqueta.className = "chk";
  var caixa = document.createElement("input");
  caixa.type = "checkbox";
  caixa.checked = Boolean(marcado);
  caixa.addEventListener("change", function () { aoMudar(caixa.checked); });
  etiqueta.appendChild(caixa);
  etiqueta.appendChild(document.createTextNode(rotulo));
  return etiqueta;
}

function esquemaAtual() {
  var colunas = colunasForm.filter(function (c) { return c.nome; }).map(function (c) {
    var saida = { nome: c.nome, tipo: c.tipo };
    if (c.obrigatorio) saida.obrigatorio = true;
    if (c.unico) saida.unico = true;
    if (c.min_len !== undefined) saida.min_len = c.min_len;
    if (c.opcoes !== undefined) saida.opcoes = c.opcoes;
    if (c.minimo !== undefined) saida.minimo = c.minimo;
    return saida;
  });
  return {
    nome: modeloAtual.nome,
    permitir_colunas_extras: true,
    colunas: colunas,
    regras: modeloAtual.regras
  };
}

function sincronizarJson() {
  $("esquema").value = JSON.stringify(esquemaAtual(), null, 2);
  $("estado").classList.remove("ruim");
}

var temporizadorJson = null;
function lerJsonEditado() {
  clearTimeout(temporizadorJson);
  temporizadorJson = setTimeout(function () {
    try {
      var dados = JSON.parse($("esquema").value);
      if (dados && Array.isArray(dados.colunas)) {
        colunasForm = dados.colunas.map(function (c) { return Object.assign({}, c); });
        desenharFormulario();
        estado("esquema atualizado.");
      }
    } catch (erro) {
      estado("JSON inválido: " + erro.message, true);
    }
  }, 500);
}

/* ---------------- python ---------------- */
async function iniciar() {
  try {
    estado("baixando o Python (uns 10 MB, só na primeira vez)…");
    var inicio = performance.now();
    pyodide = await loadPyodide({ indexURL: "https://cdn.jsdelivr.net/pyodide/v0.26.4/full/" });

    estado("preparando o pacote…");
    await pyodide.runPythonAsync([
      "import os, sys",
      "os.makedirs('/home/pyodide/pc/planilha_check', exist_ok=True)",
      "if '/home/pyodide/pc' not in sys.path:",
      "    sys.path.insert(0, '/home/pyodide/pc')"
    ].join("\n"));

    for (var i = 0; i < PACOTE.length; i++) {
      var resposta = await fetch("pkg/" + PACOTE[i], { cache: "no-cache" });
      if (!resposta.ok) throw new Error("falhou baixando " + PACOTE[i]);
      pyodide.FS.writeFile("/home/pyodide/pc/planilha_check/" + PACOTE[i],
        await resposta.text(), { encoding: "utf8" });
    }

    await pyodide.runPythonAsync([
      "import json",
      "from planilha_check import leitores, esquema as _esquema, validacao, relatorio",
      "",
      "def _abas(caminho):",
      "    return json.dumps(leitores.listar_abas(caminho), ensure_ascii=False)",
      "",
      "def _validar(caminho, texto_esquema, aba=None):",
      "    carregado = _esquema.de_texto(texto_esquema)",
      "    tabela = leitores.ler(caminho, aba=aba)",
      "    resultado = validacao.validar(tabela, carregado)",
      "    dados = resultado.como_dicionario()",
      "    dados['encoding'] = tabela.codificacao or ('aba ' + str(tabela.aba) if tabela.aba else 'desconhecido')",
      "    dados['separador'] = tabela.separador or ''",
      "    dados['aba'] = tabela.aba or ''",
      "    dados['colunas_arquivo'] = list(tabela.cabecalho)",
      "    return json.dumps(dados, ensure_ascii=False)",
      "",
      "def _html(caminho, texto_esquema, aba=None):",
      "    carregado = _esquema.de_texto(texto_esquema)",
      "    tabela = leitores.ler(caminho, aba=aba)",
      "    resultado = validacao.validar(tabela, carregado)",
      "    relatorio.gerar_html(resultado, '/tmp/relatorio.html')",
      "    with open('/tmp/relatorio.html', 'r', encoding='utf-8') as f:",
      "        return f.read()"
    ].join("\n"));

    var segundos = ((performance.now() - inicio) / 1000).toFixed(1);
    estado("pronto em " + segundos + "s. escolha um arquivo.");
    $("rodar").disabled = !arquivo;
  } catch (erro) {
    estado("não consegui iniciar o Python: " + erro.message, true);
    console.error(erro);
  }
}

/* ---------------- arquivo ---------------- */
function caminhoDoArquivo() {
  var extensao = arquivo.nome.toLowerCase().split(".").pop();
  return "/tmp/dados." + (extensao === "xlsx" || extensao === "xlsm" ? "xlsx" : "csv");
}

function usarArquivo(nome, bytes) {
  arquivo = { nome: nome, bytes: bytes };
  var kb = (bytes.length / 1024).toFixed(1);
  $("tam").textContent = kb + " KB";
  $("info").classList.add("on");
  $("info").innerHTML =
    '<span class="etiqueta">arquivo <b>' + escapar(nome) + "</b></span>" +
    '<span class="etiqueta"><b>' + kb + "</b> KB</span>";
  $("rodar").disabled = !pyodide;
  $("resultado").classList.remove("on");
  prepararAbas(nome, bytes);
}

function prepararAbas(nome, bytes) {
  var extensao = nome.toLowerCase().split(".").pop();
  var caixa = $("escolha-aba");
  if (extensao !== "xlsx" && extensao !== "xlsm") {
    caixa.classList.remove("on");
    return;
  }
  if (!pyodide) return;
  try {
    pyodide.FS.writeFile(caminhoDoArquivo(), bytes);
    var lista = JSON.parse(pyodide.runPython("_abas(" + JSON.stringify(caminhoDoArquivo()) + ")"));
    var select = $("aba");
    select.innerHTML = lista.map(function (nomeAba) {
      return '<option value="' + escapar(nomeAba) + '">' + escapar(nomeAba) + "</option>";
    }).join("");
    caixa.classList.add("on");
    estado(lista.length + " aba(s) encontradas.");
  } catch (erro) {
    caixa.classList.remove("on");
    estado("não consegui ler as abas: " + erro.message, true);
  }
}

function tratarSolta(elemento) {
  elemento.addEventListener("click", function () { $("campo").click(); });
  elemento.addEventListener("keydown", function (e) {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); $("campo").click(); }
  });
  ["dragenter", "dragover"].forEach(function (tipo) {
    elemento.addEventListener(tipo, function (e) { e.preventDefault(); elemento.classList.add("ativo"); });
  });
  ["dragleave", "drop"].forEach(function (tipo) {
    elemento.addEventListener(tipo, function (e) { e.preventDefault(); elemento.classList.remove("ativo"); });
  });
  elemento.addEventListener("drop", async function (e) {
    var item = e.dataTransfer.files[0];
    if (item) usarArquivo(item.name, new Uint8Array(await item.arrayBuffer()));
  });
}

/* ---------------- validacao ---------------- */
async function validar() {
  if (!pyodide || !arquivo) return;
  $("rodar").disabled = true;
  $("rodar").textContent = "Validando…";
  estado("validando…");
  try {
    var textoEsquema = $("esquema").value;
    try { JSON.parse(textoEsquema); }
    catch (e) { throw new Error("o esquema não é um JSON válido: " + e.message); }

    var caminho = caminhoDoArquivo();
    pyodide.FS.writeFile(caminho, arquivo.bytes);

    var aba = $("escolha-aba").classList.contains("on") ? $("aba").value : null;
    var argumentos = JSON.stringify(caminho) + ", " + JSON.stringify(textoEsquema) +
      ", " + (aba ? JSON.stringify(aba) : "None");

    var saida = await pyodide.runPythonAsync("_validar(" + argumentos + ")");
    ultimoResultado = JSON.parse(saida);
    ultimoHtml = await pyodide.runPythonAsync("_html(" + argumentos + ")");

    desenhar(ultimoResultado);
    var detectado = ultimoResultado.encoding +
      (ultimoResultado.aba ? " · aba " + ultimoResultado.aba : "") +
      (ultimoResultado.separador ? " · separador " + JSON.stringify(ultimoResultado.separador) : "");
    $("info").innerHTML = '<span class="etiqueta">arquivo <b>' + escapar(arquivo.nome) +
      "</b></span>" + '<span class="etiqueta"><b>' + (arquivo.bytes.length / 1024).toFixed(1) +
      "</b> KB</span>" + '<span class="etiqueta">' + escapar(detectado) + "</span>";
    estado("concluído — " + ultimoResultado.total_linhas + " linha(s) lidas, sem instalar nada.");
  } catch (erro) {
    estado("erro: " + erro.message, true);
    console.error(erro);
  } finally {
    $("rodar").disabled = false;
    $("rodar").textContent = "Validar arquivo";
  }
}

/* ---------------- resultado ---------------- */
function desenhar(dados) {
  var caixa = $("resultado");
  caixa.classList.add("on");

  var veredito = $("veredito");
  veredito.className = "veredito " + (dados.aprovado ? "ok" : "ruim");
  $("sinal").textContent = dados.aprovado ? "✓" : "!";
  $("titulo-veredito").textContent = dados.aprovado
    ? "Arquivo aprovado"
    : dados.total_erros + (dados.total_erros === 1 ? " erro encontrado" : " erros encontrados");
  $("sub-veredito").textContent = dados.aprovado
    ? "Todas as " + dados.total_linhas + " linhas atendem ao esquema."
    : dados.linhas_com_erro + " de " + dados.total_linhas + " linha(s) com problema.";

  var cartoes = [
    ["linhas", dados.total_linhas, ""],
    ["linhas ok", dados.linhas_ok, ""],
    ["com erro", dados.linhas_com_erro, ""],
    ["taxa ok", dados.taxa_ok, "%"]
  ];
  $("metricas").innerHTML = cartoes.map(function (item) {
    return '<div class="metrica"><div class="r">' + item[0] + '</div><div class="v" data-alvo="' +
      item[1] + '" data-sufixo="' + item[2] + '">' + item[1] + item[2] + "</div></div>";
  }).join("");

  var porColuna = dados.erros_por_coluna || [];
  if (porColuna.length) {
    var maior = Math.max.apply(null, porColuna.map(function (c) { return c.erros; }));
    $("barras").innerHTML = porColuna.map(function (c) {
      var largura = (100 * c.erros / maior).toFixed(1);
      return '<div class="barra"><span class="nome" title="' + escapar(c.coluna) + '">' +
        escapar(c.coluna) + '</span><span class="trilho"><span class="cheio" style="width:' +
        largura + '%"></span></span><span class="n">' + c.erros + "</span></div>";
    }).join("");
  } else {
    $("barras").innerHTML = "";
  }

  var select = $("filtro-coluna");
  select.innerHTML = '<option value="">todas as colunas</option>' +
    porColuna.map(function (c) {
      return '<option value="' + escapar(c.coluna) + '">' + escapar(c.coluna) +
        " (" + c.erros + ")</option>";
    }).join("");

  $("busca").value = "";
  visiveis = PAGINA;
  desenharTabela();
}

function desenharTabela() {
  if (!ultimoResultado) return;
  var termo = ($("busca").value || "").toLowerCase().trim();
  var coluna = $("filtro-coluna").value;
  var erros = (ultimoResultado.erros || []).filter(function (e) {
    if (coluna && e.coluna !== coluna) return false;
    if (!termo) return true;
    return (e.coluna + " " + e.valor + " " + e.mensagem + " " + (e.regra || ""))
      .toLowerCase().indexOf(termo) >= 0;
  });

  var corpo = $("tabela").querySelector("tbody");
  if (!erros.length) {
    corpo.innerHTML = '<tr><td colspan="4" class="sem-erros">' +
      (ultimoResultado.total_erros ? "Nenhum erro corresponde ao filtro." :
        "Nenhum erro. O arquivo atende ao esquema.") + "</td></tr>";
    $("mais").style.display = "none";
    return;
  }

  var linhaAnterior = null;
  corpo.innerHTML = erros.slice(0, visiveis).map(function (e) {
    var valor = e.valor === ""
      ? '<span class="vazio-cel">(vazio)</span>'
      : escapar(e.valor);
    var celulaLinha = e.linha === linhaAnterior
      ? '<td class="n repetida">' + e.linha + "</td>"
      : "<td class='n'>" + e.linha + "</td>";
    linhaAnterior = e.linha;
    return "<tr>" + celulaLinha + "<td class='m'>" + escapar(e.coluna) +
      "</td><td class='m v'>" + valor + "</td><td>" + escapar(e.mensagem) + "</td></tr>";
  }).join("");

  var botao = $("mais");
  if (erros.length > visiveis) {
    botao.style.display = "inline-flex";
    botao.textContent = "mostrar mais " + Math.min(PAGINA, erros.length - visiveis) +
      " de " + erros.length;
  } else {
    botao.style.display = "none";
  }
}

/* ---------------- utilidades ---------------- */
function escapar(texto) {
  return String(texto == null ? "" : texto)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function baixar(nome, conteudo, tipo) {
  var blob = new Blob([conteudo], { type: tipo });
  var link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = nome;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  setTimeout(function () { URL.revokeObjectURL(link.href); }, 4000);
}

/* ---------------- inicializacao ---------------- */
document.addEventListener("DOMContentLoaded", function () {
  iniciarTema();
  desenharFormulario();
  sincronizarJson();
  tratarSolta($("solta"));

  $("aba-form").addEventListener("click", function () {
    $("aba-form").setAttribute("aria-selected", "true");
    $("aba-json").setAttribute("aria-selected", "false");
    $("painel-form").classList.add("on");
    $("painel-json").classList.remove("on");
  });

  $("aba-json").addEventListener("click", function () {
    $("aba-json").setAttribute("aria-selected", "true");
    $("aba-form").setAttribute("aria-selected", "false");
    $("painel-json").classList.add("on");
    $("painel-form").classList.remove("on");
    sincronizarJson();
  });

  $("esquema").addEventListener("input", lerJsonEditado);

  $("campo").addEventListener("change", async function (e) {
    var item = e.target.files[0];
    if (item) usarArquivo(item.name, new Uint8Array(await item.arrayBuffer()));
  });

  $("exemplo").addEventListener("click", async function () {
    var resposta = await fetch("exemplos/clientes.csv", { cache: "no-cache" });
    var texto = await resposta.text();
    usarArquivo("clientes.csv", new TextEncoder().encode(texto));
  });

  $("exemplo-xlsx").addEventListener("click", async function () {
    modeloAtual = MODELO_PEDIDOS;
    colunasForm = MODELO_PEDIDOS.colunas.map(function (c) { return Object.assign({}, c); });
    desenharFormulario();
    sincronizarJson();
    var resposta = await fetch("exemplos/dados.xlsx", { cache: "no-cache" });
    var bytes = new Uint8Array(await resposta.arrayBuffer());
    usarArquivo("dados.xlsx", bytes);
    var select = $("aba");
    if (select.options.length > 1) {
      select.value = "Pedidos";
      validar();
    }
  });

  $("add-col").addEventListener("click", function () {
    colunasForm.push({ nome: "nova_coluna", tipo: "texto" });
    desenharFormulario();
    sincronizarJson();
  });

  $("modelo").addEventListener("click", function () {
    colunasForm = modeloAtual.colunas.map(function (c) { return Object.assign({}, c); });
    desenharFormulario();
    sincronizarJson();
    estado("modelo restaurado.");
  });

  $("rodar").addEventListener("click", validar);
  $("aba").addEventListener("change", function () { if (ultimoResultado) validar(); });
  $("busca").addEventListener("input", function () { visiveis = PAGINA; desenharTabela(); });
  $("filtro-coluna").addEventListener("change", function () { visiveis = PAGINA; desenharTabela(); });
  $("mais").addEventListener("click", function () { visiveis += PAGINA; desenharTabela(); });

  document.addEventListener("keydown", function (e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") { e.preventDefault(); validar(); }
  });

  $("baixarhtml").addEventListener("click", function () {
    if (ultimoHtml) baixar("relatorio.html", ultimoHtml, "text/html;charset=utf-8");
  });

  $("baixarjson").addEventListener("click", function () {
    if (ultimoResultado) baixar("resultado.json", JSON.stringify(ultimoResultado, null, 2), "application/json");
  });

  $("copiarcli").addEventListener("click", async function () {
    var comando = "planilha-check " + (arquivo ? arquivo.nome : "dados.csv") +
      " --schema esquema.json --html relatorio.html";
    try {
      await navigator.clipboard.writeText(comando);
      estado("comando copiado.");
    } catch (e) {
      estado("copie: " + comando);
    }
  });

  iniciar();
});
