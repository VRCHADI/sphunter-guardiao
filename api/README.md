# SPHUNTER | Missão 03 — O Guardião

Protótipo local de cadastro e autenticação via API JSON. Os exemplos e testes usam contas fictícias em `example.com`.

Para rodar sem instalar Python no host, siga o [passo a passo com Docker Compose](../docs/testes-locais.md#1-api-simples). As instruções abaixo também permitem executar diretamente com Python.

## Como executar

Extraia o ZIP e abra um terminal na pasta `sphunter-missao-03`. Com Python 3.10 ou superior, execute:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

No Windows PowerShell, use `py -m venv .venv` e `.\.venv\Scripts\Activate.ps1` nas duas primeiras linhas. O servidor escuta em `http://127.0.0.1:5000` e cria `instance/guardiao.sqlite3` na primeira execução.

Em outro terminal Bash, na mesma pasta, experimente o fluxo com `curl`:

```sh
curl -i http://127.0.0.1:5000/cadastro \
  -H 'Content-Type: application/json' \
  -d '{"email":"agente@example.com","senha":"Guardiao ficticio 03!"}'
curl -i -c sessao.txt http://127.0.0.1:5000/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"agente@example.com","senha":"Guardiao ficticio 03!"}'
curl -i -b sessao.txt http://127.0.0.1:5000/sessao
```

## Decisões

- O Flask valida no servidor o corpo JSON, o formato do e-mail e o tamanho da senha (12 a 128 caracteres). A requisição pode ter até 4096 bytes. O e-mail é convertido para minúsculas e os espaços nas pontas são removidos. A senha é preservada como recebida.
- `argon2-cffi` gera e verifica o hash Argon2id com um salt aleatório por senha. O SQLite guarda o e-mail e o hash. Uma chave primária impede duplicatas e as consultas usam parâmetros.
- O login cria um cookie de sessão assinado com `HttpOnly` e `SameSite=Lax`. Reiniciar o servidor invalida a sessão e mantém o cadastro no SQLite.

## Resultados dos testes

Com a `.venv` ativa, execute `python -m unittest discover -s tests -v`. No Python 3.12.14, os **8 testes passaram**, usando arquivos SQLite temporários.

| Caso | Resultado observado |
| --- | --- |
| Cadastro válido | `201` e e-mail normalizado no banco |
| Login válido | `200` no login e na rota de sessão com o cookie |
| Senha incorreta | `401`, mesma resposta de e-mail desconhecido |
| Entrada inválida | `400` no cadastro e no login, com `413` para corpo acima do limite |
| Cadastro duplicado | `409` e preservação do registro original |
| Persistência do hash | Argon2id validado no SQLite, senha em texto claro ausente do arquivo, hashes distintos para a mesma senha e login `200` após reabrir o banco |

O servidor também foi iniciado pelo comando `python app.py` e testado via HTTP real. Após encerrar e iniciar um novo processo com o mesmo banco, o login e a consulta da nova sessão retornaram `200`.
