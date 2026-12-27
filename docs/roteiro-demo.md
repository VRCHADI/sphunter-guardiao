# O Guardião — Roteiro da demonstração · 1.0.1

**Duração:** 1 min 14 s. O vídeo tem legendas na tela e pode ser exibido offline. Use a fala abaixo para narrar ao vivo.

| Tempo | O que mostrar e dizer |
| --- | --- |
| 00:00–00:05 | **Abertura.** “Este é O Guardião, um laboratório local de autenticação.” |
| 00:05–00:18 | **Primeiro acesso e ativação.** “Crio uma conta fictícia com senha inicial e ativo a passkey. Aqui usamos um autenticador virtual do Chromium para repetir o teste.” |
| 00:18–00:38 | **Nova sessão e missão.** “Saio e volto pelo botão Entrar com passkey. O autenticador comprova a posse da credencial. Quando a sessão é validada, a operação da missão é liberada.” |
| 00:38–00:52 | **Gateway.** “Só o Gateway publica uma porta local. Sem token, a missão recusa o acesso. O token da senha inicial ainda recebe 403. Com passkey, recebe 200. As rotas internas e o Eureka ficam fora da entrada pública.” |
| 00:52–01:07 | **Caso xz.** “O xz mostrou que uma dependência indireta pode chegar ao processo de autenticação. Aqui o build confere os hashes do que entra no pacote. Mudamos um hash esperado de propósito e o verificador recusou a divergência.” |
| 01:07–01:14 | **Fecho.** “O hash identifica o artefato aprovado. Nesta revisão, o OSV retornou zero correspondências nas 170 coordenadas Java consultadas.” |

## Se a banca pedir para ver ao vivo

1. Na raiz do repositório clonado, execute `docker compose up --build -d`. Abra `http://localhost:3000` num navegador com suporte a passkeys. Cadastre uma conta fictícia em **Primeiro acesso**, ative a passkey e saia.
2. Clique em **Entrar com passkey** e **Consultar missão**. Mostre a tela liberada. O vídeo traz as respostas HTTP capturadas da mesma execução para comparar senha, passkey e caminhos internos sem projetar um token.
3. Se perguntarem sobre xz, abra a seção **Dependências** do [README do laboratório](../laboratorio/README.md) ou a [triagem dos avisos](../laboratorio/TRIAGEM-AVISOS.md). A demonstração de integridade altera o valor esperado de um manifesto temporário, com a biblioteca intacta.

**Frase para perguntas:** “É um laboratório local com dados fictícios. A fronteira do Gateway e o uso de passkey foram demonstrados. A revisão cobre os JARs de execução. Uma publicação externa exige uma avaliação própria do ambiente.”
