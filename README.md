# SPHUNTER · Missão 03 — O Guardião

[![Python](docs/logos/python.svg)](https://www.python.org/) [![Flask](docs/logos/flask.svg)](https://flask.palletsprojects.com/) [![SQLite](docs/logos/sqlite.svg)](https://sqlite.org/) [![Argon2id](docs/logos/argon2id.svg)](https://argon2-cffi.readthedocs.io/) [![Java 21](docs/logos/java.svg)](https://openjdk.org/projects/jdk/21/) [![Spring Boot](docs/logos/spring-boot.svg)](https://spring.io/projects/spring-boot) [![Spring Cloud Gateway e Eureka](docs/logos/spring-cloud.svg)](https://spring.io/projects/spring-cloud)

[![WebAuthn](docs/logos/webauthn.svg)](https://www.w3.org/TR/webauthn-2/) [![JWT](docs/logos/jwt.svg)](https://www.rfc-editor.org/rfc/rfc7519.html) [![Maven](docs/logos/maven.svg)](https://maven.apache.org/) [![Docker Compose](docs/logos/docker.svg)](https://docs.docker.com/compose/) [![Node.js](docs/logos/node.svg)](https://nodejs.org/) [![Playwright](docs/logos/playwright.svg)](https://playwright.dev/)

O Guardião é um projeto educacional de autenticação com dados fictícios. A **API simples** cobre cadastro, login e armazenamento de senhas com Argon2id. O **laboratório com passkey** demonstra WebAuthn, rotas protegidas pelo Gateway e verificação de dependências inspirada no caso xz.

## Clonar

    git clone https://github.com/VRCHADI/sphunter-guardiao.git
    cd sphunter-guardiao

Se estiver usando a cópia em bundle, rode `git clone SPHUNTER-Guardiao.bundle sphunter-guardiao` na pasta onde salvou o arquivo.

Use Docker com Compose v2.20 ou superior. As imagens Python usam Linux x86-64.

## Rodar a API simples

    docker compose up --build --wait -d api
    docker compose exec -T api python -m unittest discover -s tests -v

A API escuta em `http://127.0.0.1:5000`. Os oito testes rodam dentro do contêiner. Veja os [comandos HTTP, resultados esperados e objetivos](docs/testes-locais.md#1-api-simples).

## Abrir a demo com passkey

    docker compose up --build -d

Abra **http://localhost:3000** no Chrome ou Edge recente. Em **Primeiro acesso**, cadastre uma conta fictícia com senha de pelo menos 15 caracteres. Clique em **Ativar passkey**, confirme no autenticador e saia. Volte por **Entrar com passkey** e selecione **Consultar missão**.

- [Roteiro local e suíte automatizada](docs/testes-locais.md#2-laboratório-com-passkey)
- [Prova no SQLite antes e depois da passkey](docs/testes-locais.md#25-comprovar-o-armazenamento-no-sqlite)
- [Vídeo de 1 min 14 s](demos/demo-guardiao.mp4) e [roteiro da demonstração](docs/roteiro-demo.md)
- [Ensaio de integridade inspirado no xz](docs/testes-locais.md#3-demonstração-e-lição-do-caso-xz)
- [Triagem Java da versão 1.0.1](laboratorio/TRIAGEM-AVISOS.md) e [relatório do experimento](laboratorio/EXPERIMENTO.md)

## Arquitetura

[![Diagrama da arquitetura, com navegador, Gateway, Eureka, emissor e serviço interno](docs/diagramas/arquitetura.png)](docs/diagramas/arquitetura.svg)

## Fluxo de autenticação

[![Fluxograma do cadastro da passkey, do login e da consulta protegida](docs/diagramas/fluxo-passkey.png)](docs/diagramas/fluxo-passkey.svg)

## Estrutura do repositório

| Pasta | Conteúdo |
| --- | --- |
| [`api/`](api/) | API Flask com SQLite, Argon2id e oito testes |
| [`laboratorio/`](laboratorio/) | Gateway, Eureka, emissor WebAuthn, recurso protegido e suíte de navegador |
| [`docs/`](docs/) | Diagramas editáveis, instruções de teste e roteiro de apresentação |
| [`demos/`](demos/) | Vídeo local da versão 1.0.1 |

Para encerrar a execução e preservar os bancos e chaves nos volumes, rode `docker compose --profile api down`.

Logos de tecnologia obtidos de [Simple Icons](https://simpleicons.org/) e do [projeto Playwright](https://playwright.dev/).
