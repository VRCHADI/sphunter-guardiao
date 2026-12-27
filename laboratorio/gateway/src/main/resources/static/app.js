"use strict";

const elemento = (id) => document.getElementById(id);
let token = "";

function informar(texto, erro = false) {
  const mensagem = elemento("mensagem");
  mensagem.textContent = texto;
  mensagem.classList.toggle("erro", erro);
  mensagem.hidden = !texto;
}

async function api(caminho, { dados, autorizar = false } = {}) {
  const headers = new Headers();
  if (dados !== undefined) headers.set("Content-Type", "application/json");
  if (autorizar) headers.set("Authorization", "Bearer " + token);
  const resposta = await fetch(caminho, {
    method: dados === undefined ? "GET" : "POST",
    body: dados === undefined ? undefined : JSON.stringify(dados),
    headers,
    credentials: "omit",
    cache: "no-store",
  });
  const resultado = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    const erro = new Error(resultado.erro || "Não foi possível concluir a operação.");
    erro.status = resposta.status;
    throw erro;
  }
  return resultado;
}

function sair() {
  token = "";
  elemento("sessao").hidden = true;
  elemento("acesso").hidden = false;
  elemento("resultado").hidden = true;
  elemento("secao").textContent = "Entrar";
}

async function abrirSessao(resposta) {
  token = resposta.token;
  try {
    const sessao = await api("/api/sessao", { autorizar: true });
    const passkey = sessao.metodo === "passkey";
    elemento("acesso").hidden = true;
    elemento("sessao").hidden = false;
    elemento("ativar").hidden = passkey;
    elemento("abrir").hidden = !passkey;
    elemento("secao").textContent = "Sessão ativa";
    elemento("metodo").textContent = passkey
      ? "Identidade verificada com passkey."
      : "Senha inicial confirmada. Ative a passkey para consultar a missão.";
  } catch (erro) {
    sair();
    throw erro;
  }
}

function executar(operacao) {
  return async (evento) => {
    evento.preventDefault();
    const botoes = [...document.querySelectorAll("button")];
    for (const botao of botoes) botao.disabled = true;
    informar("");
    try {
      await operacao(evento);
    } catch (erro) {
      if (erro.status === 401 && token) sair();
      const texto = erro.name === "NotAllowedError"
        ? "A passkey não foi confirmada. Tente novamente."
        : erro.message;
      informar(texto, true);
    } finally {
      for (const botao of botoes) botao.disabled = false;
    }
  };
}

async function usarPasskey(ativar) {
  if (!window.PublicKeyCredential?.parseCreationOptionsFromJSON
      || !window.PublicKeyCredential?.parseRequestOptionsFromJSON) {
    throw new Error("Abra este endereço localhost em um navegador com suporte atual a passkeys.");
  }
  const caminho = ativar ? "/api/passkey/ativar" : "/api/passkey/entrar";
  const { id, opcoes } = await api(caminho + "/opcoes", { dados: {}, autorizar: ativar });
  const credencial = ativar
    ? await navigator.credentials.create({
        publicKey: PublicKeyCredential.parseCreationOptionsFromJSON(opcoes),
      })
    : await navigator.credentials.get({
        publicKey: PublicKeyCredential.parseRequestOptionsFromJSON(opcoes),
      });
  if (!credencial) throw new Error("A passkey não foi confirmada.");
  const entrada = await api(caminho + "/confirmar", {
    dados: { id, credencial: credencial.toJSON() },
    autorizar: ativar,
  });
  await abrirSessao(entrada);
}

elemento("conta").addEventListener("submit", executar(async (evento) => {
  const dados = { email: elemento("email").value, senha: elemento("senha").value };
  try {
    if (evento.submitter?.value === "cadastro") await api("/api/cadastro", { dados });
    await abrirSessao(await api("/api/login", { dados }));
  } finally {
    elemento("senha").value = "";
  }
}));
elemento("passkey").addEventListener("click", executar(() => usarPasskey(false)));
elemento("ativar").addEventListener("click", executar(() => usarPasskey(true)));
elemento("abrir").addEventListener("click", executar(async () => {
  const dados = await api("/api/missao", { autorizar: true });
  elemento("resultado").textContent = dados.missao + " · " + dados.situacao;
  elemento("resultado").hidden = false;
}));
elemento("sair").addEventListener("click", executar(sair));
