# SPHUNTER · O Guardião

Laboratório local que estende a Missão 03 com login WebAuthn e publicação seletiva de uma API. Use apenas contas fictícias. O [relatório experimental](EXPERIMENTO.md) descreve as hipóteses, os resultados medidos e os limites do ensaio.

## Executar

Com Docker e Docker Compose v2.20 ou superior em Linux x86-64, na [raiz do repositório](../README.md):

    docker compose up --build -d

Abra **http://localhost:3000** num navegador com suporte a passkeys. Use o nome `localhost`, que é a origem configurada no WebAuthn. Em **Primeiro acesso**, crie uma conta fictícia com senha inicial de pelo menos 15 caracteres, ative a passkey e saia. Depois, use **Entrar com passkey** e consulte a missão. A ativação desabilita a senha daquela conta e limpa o campo de hash no banco. O laboratório admite uma passkey por conta e a perda da credencial exige uma nova conta fictícia.

O Gateway é a entrada do navegador. Eureka resolve o emissor pelo nome. O Gateway e o serviço de missão validam o token com a chave pública. O emissor usa a chave privada. Para parar os contêineres e preservar os volumes, use `docker compose down`.

## Repetir o ensaio

Com Node.js 22 ou superior e o laboratório iniciado, na raiz do repositório:

    npm --prefix laboratorio/tests ci
    npm --prefix laboratorio/tests exec -- playwright install chromium
    npm --prefix laboratorio/tests test

O teste usa um autenticador virtual do Chromium. Ele para o emissor, mede a rota protegida e reinicia o emissor. Faça a repetição numa instância dedicada do laboratório. Use `CHROMIUM_PATH` se já tiver um Chromium compatível.

Para testar também a rejeição após expirar um token, inicie o laboratório com `TOKEN_TTL=45 docker compose up -d` e rode `VERIFICAR_EXPIRACAO=1 npm --prefix laboratorio/tests test`. O [guia de testes](../docs/testes-locais.md#2-laboratório-com-passkey) reúne os resultados esperados e seus objetivos.

## Superfície publicada

| Rota no Gateway | Acesso |
| --- | --- |
| `GET /` | Tela local de login |
| `POST /api/cadastro`, `POST /api/login` | Primeiro acesso e grupo de comparação |
| `POST /api/passkey/ativar/{opcoes,confirmar}` | Sessão de senha inicial com permissão de cadastro de passkey |
| `POST /api/passkey/entrar/{opcoes,confirmar}` | Login WebAuthn |
| `GET /api/sessao` | Token válido de sessão |
| `GET /api/missao` | Token com permissão da operação, emitido após verificação da passkey |

O serviço de missão recebe `/interno/missao` na rede Docker. O Gateway traduz a rota pública e tem uma lista explícita de caminhos permitidos. Emissor, serviço de missão e Eureka usam a rede privada. O SQLite é um arquivo no volume do emissor. O token de acesso fica na memória da página. Sair ou recarregar limpa essa cópia.

## Dependências

As imagens-base têm digest fixado. Os arquivos `issuer/requirements.*.lock` fixam os wheels Python por versão e SHA-256. Os manifestos `gateway/dependencias.sha256` e `discovery/dependencias.sha256` listam os JARs efetivamente empacotados, e a compilação falha se a lista ou os hashes mudarem. A versão 1.0.1 inclui a [triagem dos avisos Java e o reteste](TRIAGEM-AVISOS.md). As credenciais e chaves de assinatura são geradas nos volumes locais.
