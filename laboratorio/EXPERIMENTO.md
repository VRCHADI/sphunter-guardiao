# Superfície pública e continuidade da autorização no Guardião

As contagens e medições desta página são da versão 1.0.0. O [reteste da versão 1.0.1](TRIAGEM-AVISOS.md) registra a revisão das dependências e a nova execução da demonstração.

## Pergunta de pesquisa

Após migrar uma conta de senha para WebAuthn, o Guardião consegue expor uma operação por um único Gateway, manter a regra de autorização no serviço interno e atender sessões já emitidas durante a indisponibilidade do emissor?

O caso xz motivou a revisão das dependências e da distribuição das chaves. O relato original cita latência, consumo de CPU e erros no Valgrind. Neste laboratório, o desligamento controlado de um serviço mede uma propriedade da arquitetura. A latência é uma medida descritiva do ensaio. [Relato original de Andres Freund](https://www.openwall.com/lists/oss-security/2024/03/29/4)

## Arquitetura e hipóteses

1. **Passkey como entrada principal.** O usuário prova posse da credencial no navegador por WebAuthn, com verificação local de usuário e credencial descobrível. A senha inicial serve ao cadastro e à ativação. Depois da ativação, o emissor deixa de aceitar a senha daquela conta e guarda a chave pública da passkey. [W3C WebAuthn](https://www.w3.org/TR/webauthn-2/)
2. **Contrato público limitado.** O Gateway aceita somente o conjunto explícito de rotas do laboratório. O navegador chama `GET /api/missao`, que o Gateway traduz para `GET /interno/missao`. O serviço interno verifica o token novamente e aplica a regra de negócio que exige uma sessão de passkey. O Eureka fornece descoberta de serviços na rede interna. [Spring Security Resource Server](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html) · [Spring Cloud Netflix](https://docs.spring.io/spring-cloud-netflix/reference/spring-cloud-netflix.html)
3. **Verificação independente do emissor.** O emissor assina com RS256 e guarda a chave privada em volume próprio. Gateway e serviço de missão recebem apenas a chave pública. A hipótese é que tokens válidos já emitidos continuem aceitos até o vencimento durante uma parada do emissor. O token carrega um identificador opaco, o método de autenticação e permissões. [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)

## Protocolo

Rodar a tela no Chromium com um autenticador virtual, usando contas fictícias. Comparar o token inicial de senha e o token emitido após usar a passkey na mesma rota de missão. Testar as rotas internas no endereço público e inspecionar as portas publicadas dos contêineres. Consultar a operação 20 vezes com o emissor disponível e 20 vezes após pará-lo, utilizando o mesmo token ainda válido. Reiniciar o emissor e repetir o login com a passkey gravada. Aguardar o vencimento do token anterior e tentar a operação novamente.

Para verificação de dependências, construir as imagens a partir de bases com digest fixo, validar os hashes dos wheels Python e comparar os JARs embalados com dois manifestos aprovados. Repetir a comparação com um manifesto temporário alterado e esperar uma falha.

## Evidência por risco

| Risco | Controle | Resultado observado |
| --- | --- | --- |
| Dependência transitiva mudando a pilha executada | Wheels fixados por hash e manifestos dos JARs incorporados | Build aceitou 105 JARs no Gateway e 110 no Eureka. A verificação recusou o manifesto alterado |
| Exposição de topologia e caminhos internos | Rede privada e rotas explícitas no Gateway | Só o Gateway publicou porta. `/interno/missao` e `/eureka/apps` receberam `403` na entrada |
| Resposta de autenticação usada duas vezes | Desafio de uso único, vinculado à operação, com expiração e verificação WebAuthn | A mesma resposta recebeu `400` na segunda tentativa |
| Sessão inicial usada para uma operação que exige passkey | Permissões distintas no token e verificação no recurso | Token de senha recebeu `403`. Token de passkey recebeu `200` |
| Emissor indisponível | Verificação por chave pública no Gateway e no recurso | Novo login indisponível. A operação respondeu `200` em 20 de 20 consultas com token vigente. Login por passkey voltou a funcionar após o reinício |
| Uso de sessão vencida | Validação da expiração no Gateway e no recurso | O Gateway recusou o token vencido com `401` |

## Medidas

Execução em Docker 29.9.2, Java 21 e Chromium 156, com TTL de 45 s configurado para a verificação de expiração. As amostras são a duração de cada requisição HTTP e leitura da resposta por um cliente local. Os percentis usam o posto mais próximo.

| Condição | Respostas `200` | Mediana por posto | P95 |
| --- | ---: | ---: | ---: |
| Emissor disponível | 20/20 | 6,86 ms | 12,80 ms |
| Emissor desligado | 20/20 | 7,34 ms | 16,20 ms |

O fluxo de senha inicial, a criação da passkey, o login posterior e a consulta da missão foram exercitados pela tela real do Gateway no Chromium. O teste também confirmou a rejeição de dados inválidos, cadastro duplicado, senha incorreta e senha desativada após o cadastro da passkey.

## Limites

O ensaio usa um navegador, um autenticador virtual, um host e uma sequência fixa de consultas. Os tempos medidos caracterizam essa execução local. Gateway e Eureka também introduzem dependências adicionais. O isolamento evita distribuir a chave de assinatura, e um comprometimento do próprio emissor continua relevante. Os hashes verificam igualdade com os artefatos aprovados. A análise de procedência, de vulnerabilidades e dos plugins de build exige controles próprios.

O laboratório usa uma passkey por conta, bootstrap por senha e expiração curta de tokens. Encerrar a sessão na tela apaga a cópia local, e o token expirará no prazo emitido. Revogação antecipada, recuperação de conta, autenticação entre serviços e rotação de chaves são decisões de uma implantação futura. A autorização demonstrada é específica da rota de missão.
