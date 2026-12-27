"use strict";

const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const { randomUUID } = require("node:crypto");
const { performance } = require("node:perf_hooks");
const { resolve } = require("node:path");
const { setTimeout: esperar } = require("node:timers/promises");
const { chromium } = require("playwright");

const origem = "http://localhost:3000";
const projeto = resolve(__dirname, "..", "..");
const conta = { email: "agente-" + randomUUID() + "@example.com", senha: "Senha inicial fictícia 03!" };

function compose(...args) {
  return execFileSync("docker", ["compose", ...args], {
    cwd: projeto, encoding: "utf8", timeout: 30_000,
  }).trim();
}

async function requisitar(rota, { dados, token } = {}) {
  const headers = {};
  if (dados !== undefined) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = "Bearer " + token;
  return fetch(origem + rota, {
    method: dados === undefined ? "GET" : "POST",
    body: dados === undefined ? undefined : JSON.stringify(dados),
    headers,
    signal: AbortSignal.timeout(4000),
  });
}

async function status(rota, esperado, opcoes) {
  const resposta = await requisitar(rota, opcoes);
  assert.equal(resposta.status, esperado, rota);
  await resposta.arrayBuffer();
  return resposta;
}

async function aguardarRoteamento() {
  for (let tentativa = 0; tentativa < 45; tentativa += 1) {
    try {
      const resposta = await requisitar("/api/login", { dados: {} });
      if (resposta.status === 400) return;
    } catch {
      // Enquanto os contêineres sobem, o Gateway ainda pode estar indisponível.
    }
    await esperar(1000);
  }
  throw new Error("O emissor ainda não está acessível pelo Gateway.");
}

async function cliqueComResposta(page, nome, rota, esperado) {
  const capturar = page.waitForResponse((resp) => new URL(resp.url()).pathname === rota);
  await page.getByRole("button", { name: nome, exact: true }).click();
  const resposta = await capturar;
  assert.equal(resposta.status(), esperado, rota);
  return resposta;
}

async function medirSituacao(situacao, token) {
  const tempos = [];
  for (let amostra = 0; amostra < 20; amostra += 1) {
    const inicio = performance.now();
    const resposta = await requisitar("/api/missao", { token });
    assert.equal(resposta.status, 200, situacao);
    await resposta.arrayBuffer();
    tempos.push(performance.now() - inicio);
  }
  tempos.sort((a, b) => a - b);
  return {
    situacao, n: tempos.length,
    p50_ms: Math.round(tempos[9] * 100) / 100,
    p95_ms: Math.round(tempos[18] * 100) / 100,
  };
}

async function main() {
  await aguardarRoteamento();
  const browser = await chromium.launch({
    executablePath: process.env.CHROMIUM_PATH || undefined,
  });
  let emissorParado = false;
  try {
    const page = await browser.newPage({ viewport: { width: 1240, height: 840 } });
    page.setDefaultTimeout(12_000);
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("WebAuthn.enable");
    await cdp.send("WebAuthn.addVirtualAuthenticator", {
      options: {
        protocol: "ctap2",
        transport: "internal",
        hasResidentKey: true,
        hasUserVerification: true,
        isUserVerified: true,
        automaticPresenceSimulation: true,
      },
    });
    const falhasJs = [];
    page.on("pageerror", (erro) => falhasJs.push(erro.message));

    await page.goto(origem);
    await page.getByRole("heading", { name: "O Guardião" }).waitFor();
    if (process.env.CAPTURA) await page.screenshot({ path: process.env.CAPTURA });
    await status("/api/missao", 401);
    await status("/api/cadastro", 400, { dados: { email: "inválido", senha: "curta" } });
    await page.getByText("Primeiro acesso", { exact: true }).click();
    await page.getByLabel("E-mail", { exact: true }).fill(conta.email);
    await page.getByLabel("Senha inicial", { exact: true }).fill(conta.senha);
    const inicial = await cliqueComResposta(page, "Criar conta", "/api/login", 200);
    const senha = await inicial.json();
    await page.getByText("Senha inicial confirmada.", { exact: false }).waitFor();
    await status("/api/cadastro", 409, { dados: conta });
    await status("/api/login", 401, { dados: { ...conta, senha: "Outra senha fictícia 03!" } });
    await status("/api/missao", 403, senha);
    console.log("OK cadastro, senha inicial, duplicata e acesso insuficiente com token de senha");
    console.log("Objetivo do teste é preservar a conta original e restringir a senha inicial à ativação.");

    await cliqueComResposta(page, "Ativar passkey", "/api/passkey/ativar/confirmar", 201);
    await page.getByText("Identidade verificada com passkey.", { exact: true }).waitFor();
    await status("/api/login", 401, { dados: conta });
    await page.getByRole("button", { name: "Sair", exact: true }).click();
    const login = await cliqueComResposta(page, "Entrar com passkey", "/api/passkey/entrar/confirmar", 200);
    const credencial = await login.json();
    await status("/api/passkey/entrar/confirmar", 400, { dados: login.request().postDataJSON() });
    await page.getByRole("button", { name: "Consultar missão" }).click();
    await page.getByText("O Guardião · Acesso liberado", { exact: true }).waitFor();
    console.log("OK navegador: cadastro de passkey, login sem senha, resposta de uso único e missão");
    console.log("Objetivo do teste é verificar o login com passkey e o descarte do desafio já usado.");

    await status("/interno/missao", 403, credencial);
    await status("/eureka/apps", 403, credencial);
    await status("/actuator/env", 403, credencial);
    await status("/actuator/env", 403, { ...credencial, dados: {} });
    const internos = compose("ps", "-q", "emissor", "discovery", "recurso").split("\n");
    assert.equal(internos.length, 3);
    for (const id of internos) {
      const bindings = execFileSync("docker", ["inspect", "--format",
        "{{json .HostConfig.PortBindings}}", id], { encoding: "utf8", timeout: 5000 });
      assert.equal(Object.keys(JSON.parse(bindings) || {}).length, 0);
    }
    console.log("OK rotas internas e Actuator fora do Gateway, serviços internos sem portas publicadas");
    console.log("Objetivo do teste é limitar o acesso à superfície publicada pelo Gateway.");

    const amostras = [await medirSituacao("emissor disponível", credencial.token)];
    compose("stop", "-t", "1", "emissor");
    emissorParado = true;
    const indisponivel = await requisitar("/api/passkey/entrar/opcoes", { dados: {} });
    assert.ok(indisponivel.status >= 500, "A emissão deveria estar indisponível");
    amostras.push(await medirSituacao("emissor parado", credencial.token));
    console.log("OK token já emitido e operação continuam válidos enquanto o emissor está parado");
    console.log("Objetivo do teste é comprovar que o Gateway e o recurso validam o token vigente de forma independente.");
    compose("start", "emissor");
    emissorParado = false;
    console.log(JSON.stringify(amostras));
    await aguardarRoteamento();
    await page.getByRole("button", { name: "Sair", exact: true }).click();
    await cliqueComResposta(page, "Entrar com passkey", "/api/passkey/entrar/confirmar", 200);
    await page.getByText("Identidade verificada com passkey.", { exact: true }).waitFor();
    console.log("OK passkey continua funcionando depois que o emissor volta");
    console.log("Objetivo do teste é comprovar que a credencial persiste no banco após o reinício.");

    if (process.env.VERIFICAR_EXPIRACAO === "1") {
      assert.ok(credencial.expires_in <= 60, "Inicie o emissor com TOKEN_TTL de até 60 s.");
      const claims = JSON.parse(Buffer.from(credencial.token.split(".")[1], "base64url"));
      await esperar(Math.max(0, claims.exp * 1000 - Date.now() + 1100));
      await status("/api/missao", 401, credencial);
      console.log("OK token expirado é recusado");
      console.log("Objetivo do teste é comprovar que a autorização termina no vencimento do token.");
    }
    assert.deepEqual(falhasJs, []);
  } finally {
    if (emissorParado) compose("start", "emissor");
    await browser.close();
  }
}

main().catch((erro) => {
  console.error(erro);
  process.exitCode = 1;
});
