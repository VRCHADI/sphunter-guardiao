# Testes locais do Guardião

Execute os comandos a partir da raiz do repositório. Use somente dados fictícios. A API simples é independente do laboratório com passkey. Para observar as respostas HTTP manualmente, use Bash e cURL.

## 1. API simples

### 1.1 Rodar a suíte no contêiner

    docker compose up --build --wait -d api
    docker compose exec -T api python -m unittest discover -s tests -v

**Esperado:** oito testes com resultado `OK`.

**Objetivo.** Verificar cadastro, autenticação, sessão, entrada inválida, tamanho máximo da requisição, duplicidade, persistência no SQLite e hashes distintos para senhas iguais.

### 1.2 Preparar os dados fictícios

    url=http://127.0.0.1:5000
    email="banca-$(date +%s)@example.com"
    senha='Senha fictícia para a banca 03!'
    dados=$(printf '{"email":"%s","senha":"%s"}' "$email" "$senha")
    cookies=$(mktemp)

### 1.3 Cadastro válido

    curl -sS -w '\nHTTP %{http_code}\n' "$url/cadastro" \
      -H 'Content-Type: application/json' -d "$dados"

**Esperado:** `201`.

**Objetivo.** Confirmar que o servidor valida e grava uma conta nova.

### 1.4 Cadastro duplicado

    curl -sS -w '\nHTTP %{http_code}\n' "$url/cadastro" \
      -H 'Content-Type: application/json' -d "$dados"

**Esperado:** `409`.

**Objetivo.** Verificar que a unicidade do e-mail protege o registro existente.

### 1.5 Entrada inválida

    curl -sS -w '\nHTTP %{http_code}\n' "$url/cadastro" \
      -H 'Content-Type: application/json' -d '{"email":"invalido","senha":"curta"}'

**Esperado:** `400`.

**Objetivo.** Confirmar que a validação roda no servidor, inclusive em chamadas feitas diretamente à API.

### 1.6 Senha incorreta

    incorretos=$(printf '{"email":"%s","senha":"Senha fictícia incorreta 03!"}' "$email")
    curl -sS -w '\nHTTP %{http_code}\n' "$url/login" \
      -H 'Content-Type: application/json' -d "$incorretos"

**Esperado:** `401`.

**Objetivo.** Confirmar que uma senha incorreta é recusada mesmo para uma conta existente.

### 1.7 Login válido e sessão

    curl -sS -w '\nHTTP %{http_code}\n' "$url/login" \
      -H 'Content-Type: application/json' -d "$dados" -c "$cookies"
    curl -sS -w '\nHTTP %{http_code}\n' "$url/sessao" -b "$cookies"

**Esperado:** `200` no login e `200` na consulta com cookie.

**Objetivo.** Verificar se a autenticação bem-sucedida cria uma sessão utilizável.

### 1.8 Persistência após reiniciar

    docker compose restart api
    docker compose up --wait -d api
    curl -sS -w '\nHTTP %{http_code}\n' "$url/login" \
      -H 'Content-Type: application/json' -d "$dados"
    rm -- "$cookies"

**Esperado:** `200` com as credenciais originais. A suíte de 1.1 verifica o formato Argon2id do hash gravado.

**Objetivo.** Confirmar que o cadastro e o hash sobrevivem ao reinício do contêiner.

## 2. Laboratório com passkey

### 2.1 Primeiro acesso no navegador

1. Execute `docker compose up --build -d`.
2. Abra `http://localhost:3000` no Chrome ou Edge recente. Use o nome `localhost`, configurado como origem WebAuthn.
3. Em **Primeiro acesso**, registre uma conta fictícia com uma senha de 15 a 128 caracteres. Para demonstrar o armazenamento da senha, siga o [teste de armazenamento no SQLite](#25-comprovar-o-armazenamento-no-sqlite) antes de ativar a passkey. Para seguir direto ao login, clique em **Ativar passkey** e confirme no autenticador.
4. Clique em **Sair**. Em seguida, use **Entrar com passkey**.

**Esperado:** a tela informa que a identidade foi verificada com passkey.

**Objetivo.** Demonstrar a transição da senha inicial para uma credencial WebAuthn. Depois da ativação, o emissor desabilita a senha inicial daquela conta.

### 2.2 Consultar a missão e observar a fronteira

1. Na sessão com passkey, clique em **Consultar missão**.
2. Em outro terminal, rode `curl -sS -o /dev/null -w '%{http_code}\n' http://localhost:3000/api/missao`.
3. Rode `docker compose ps` para conferir quais portas o laboratório publicou.

**Esperado:** a tela exibe **O Guardião · Acesso liberado**. A consulta sem token retorna `401`. Entre os serviços do laboratório, somente o Gateway publica porta no host. A API simples na porta 5000 é um perfil independente.

**Objetivo.** Demonstrar que publicar a entrada do Gateway permite chegar à rota, enquanto o token com o escopo correto autoriza a operação. A suíte também verifica `403` com o token obtido pela senha inicial.

### 2.3 Rodar a suíte de navegador

Com Node.js 22 ou superior no host, e com os contêineres ativos:

    npm --prefix laboratorio/tests ci
    npm --prefix laboratorio/tests exec -- playwright install chromium
    npm --prefix laboratorio/tests test

Em Linux, se o Playwright indicar bibliotecas de sistema ausentes, instale os requisitos do Chromium com `npm --prefix laboratorio/tests exec -- playwright install --with-deps chromium`. Para usar um Chromium compatível já instalado, defina `CHROMIUM_PATH` ao executar a suíte.

**Esperado:** todos os grupos imprimem `OK`. A suíte usa uma conta fictícia diferente a cada execução e reinicia o emissor. Execute em uma instância local dedicada a testes.

**Objetivo.** Repetir no Chromium o cadastro, o login por passkey, a rejeição de respostas repetidas, as permissões por rota e a operação com o emissor parado. Depois do reinício, a suíte confirma que a passkey segue utilizável.

### 2.4 Repetir com expiração do token

    TOKEN_TTL=45 docker compose up -d
    VERIFICAR_EXPIRACAO=1 npm --prefix laboratorio/tests test
    docker compose up -d

**Esperado:** depois de vencer, o token recebe `401`. A última linha volta à validade padrão do laboratório.

**Objetivo.** Demonstrar que a verificação independente do emissor respeita o prazo do token.

### 2.5 Comprovar o armazenamento no SQLite

1. Na raiz do repositório, rode `docker compose up --build -d` e abra `http://localhost:3000`.
2. Em **Primeiro acesso**, crie uma conta fictícia com uma senha de pelo menos 15 caracteres. Use um e-mail novo, por exemplo `banca-hash@example.com`. Quando aparecer **Ativar passkey**, pare nessa tela.
3. No terminal, rode o comando abaixo com o mesmo e-mail.

   ```bash
   sh laboratorio/tests/provar-hash.sh banca-hash@example.com
   ```

4. Clique em **Ativar passkey**, confirme no autenticador e rode o mesmo comando novamente.
5. Clique em **Sair**. Tente entrar com a senha inicial em **Primeiro acesso** e observe a recusa. Depois, clique em **Entrar com passkey** para comprovar que a conta continua acessível.

| Momento | Formato de `senha_hash` | Tamanho observado | Passkey cadastrada |
| --- | --- | ---: | --- |
| Antes da ativação | Argon2id | 97 caracteres | Não |
| Depois da ativação | Campo vazio | 0 caracteres | Sim |

**Objetivo.** Confirmar que o emissor grava um hash Argon2id, limpa o campo após a ativação e passa a autenticar a conta por passkey. O script consulta o SQLite em modo somente leitura e exibe o formato, o tamanho e a presença da passkey. A prova cobre o registro ativo. Cópias antigas do banco ficam fora desta verificação.

## 3. Demonstração e lição do caso xz

Abra o [vídeo local de 1 min 14 s](../demos/demo-guardiao.mp4) e acompanhe o [roteiro da banca](roteiro-demo.md). O vídeo usa a versão 1.0.1 e um autenticador virtual do Chromium.

Com o laboratório iniciado, rode:

    sh laboratorio/tests/integridade.sh

**Esperado:** os manifestos originais são aceitos e uma cópia temporária com um hash divergente é recusada. O ensaio usa o binário original dos contêineres. O build também confere os manifestos.

**Objetivo.** Mostrar que uma dependência transitiva entra na fronteira de confiança. O hash confirma o artefato esperado, e a [triagem dos avisos](../laboratorio/TRIAGEM-AVISOS.md) registra a avaliação das versões.
