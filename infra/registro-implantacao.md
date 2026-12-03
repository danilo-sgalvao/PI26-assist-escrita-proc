# Registro de implantação na AWS

Versão: 0.4 · Data: 03/12/2026 · Autor: Danilo Galvão, com apoio de IA · Revisor: pendente · Estado: ambientes `dev` e `hml` no ar para a entrega; `v2.0.0` implantada pela pipeline; NAT e banco ligados

Este arquivo registra cada implantação e cada teste feitos na conta AWS do projeto: o que foi feito, como, com que resultado e com que evidência. O passo a passo para repetir está no [README](README.md). Cada nova sessão entra como uma seção nova no fim, e as anteriores não são alteradas.

O repositório é público. Por isso, este registro não traz o número da conta, o endereço do banco nem os IDs e URLs dos recursos. Consulte esses valores nas saídas das stacks:

```powershell
aws cloudformation describe-stacks --stack-name entrelinhas-base --query "Stacks[0].Outputs"
aws cloudformation describe-stacks --stack-name entrelinhas --query "Stacks[0].Outputs"
aws cloudformation describe-stacks --stack-name entrelinhas-f3 --query "Stacks[0].Outputs"
aws cloudformation describe-stacks --stack-name entrelinhas-dev --query "Stacks[0].Outputs"
aws cloudformation describe-stacks --stack-name entrelinhas-hml --query "Stacks[0].Outputs"
```

## 26/11/2026: primeiro deploy

**Objetivo:** implantar a stack atual e testá-la com dados sintéticos antes da fatia 1. Até aqui, o código só tinha sido testado com dublês. Os riscos estavam na infraestrutura: autenticação IAM no RDS, Lambdas dentro da VPC e chamada ao Bedrock.

### Resumo

| Etapa | Resultado |
|---|---|
| 1. Stack de pré-requisitos (`entrelinhas-base`) | Criada |
| 2. Banco preparado pelo CloudShell | Tabelas e usuário da aplicação criados |
| 3. Chamada real ao Bedrock | **Defeito 1** achado e corrigido no PR #70 |
| 4. Stack da aplicação (`entrelinhas`) | Criada. **Defeito 2** achado, corrigido no PR #70 e reimplantado |
| 5. Site publicado no CloudFront | Abre a tela de entrada |
| 6. Teste ponta a ponta com dados sintéticos | **Não feito**: ficou para a próxima sessão |
| 7. Desligamento do NAT e do banco | Feito |

**Ainda não verificado na AWS:**
- as Lambdas conectando ao PostgreSQL real por IAM;
- a cadeia S3 → SNS → SQS → processador;
- o Bedrock chamado de dentro da VPC;
- a gravação no DynamoDB;
- o aviso pelo WebSocket;
- o `GET` restrito ao dono.

São justamente os riscos que motivaram o deploy, e o teste ponta a ponta existe para cobri-los.

### Ambiente

- **Conta:** projeto AWS na nova experiência (plano gratuito com créditos), com uma única região, **us-east-2**. Todos os recursos regionais ficam nela; o CloudFront é global.
- **Ferramentas:**
  - AWS CLI 2.42.4 e SAM CLI 1.174.1;
  - Docker Desktop, para o `sam build --use-container` e para os testes;
  - na máquina, Node 22.14. Ele não basta para os testes do frontend (ver "Problemas e observações").
- **Código implantado:**
  - pré-requisitos: branch `feat/infra-pre-requisitos-aws` (commit `84dba1f`);
  - aplicação: branch `fix/processador-tool-use` (PR #70, commits `ac18aab` e `e9ec777`), ainda fora da `main`.

### 1. Pré-requisitos (stack `entrelinhas-base`)

- **O que é:** o `infra/pre-requisitos.yaml` cria a rede, o NAT (que liga e desliga), os endpoints de S3 e DynamoDB e o PostgreSQL.
- **Parâmetros:** `NatLigado=sim`; o resto ficou no padrão (PostgreSQL 17, `db.t4g.micro`, banco `entrelinhas`, usuário `entrelinhas_app`).
- **Como:**
  - `sam validate --lint` sem erros;
  - change set gerado e revisado antes de criar: 22 recursos a adicionar.
- **Resultado:** `CREATE_COMPLETE`, com o PostgreSQL na versão 17.9.
- **Lacuna:** a verificação de segurança com `cfn-guard` não foi rodada, porque a ferramenta não estava instalada. No lugar dela, foi feita uma revisão manual.

### 2. Banco (CloudShell em VPC)

- **Por que o CloudShell:** o banco não tem acesso público. Por isso, a migração roda num ambiente CloudShell em VPC:
  - fica numa sub-rede privada, com o security group `GrupoAdministracao`;
  - a saída para a internet passa pelo NAT, para clonar o repositório e instalar o `psql`.
- **Comandos:**

  ```bash
  aws cloudformation wait stack-create-complete --stack-name entrelinhas-base
  git clone -q -b feat/infra-pre-requisitos-aws https://github.com/danilo-sgalvao/PI26-assist-escrita-proc.git
  bash PI26-assist-escrita-proc/infra/scripts/preparar-banco.sh entrelinhas-base
  ```

- **Resultado:**

  ```text
  Aplicando 001_inicial.sql
  Configurando o usuário da aplicação entrelinhas_app
   Schema |   Name   | Type  |          Access privileges
  --------+----------+-------+--------------------------------------
   public | conexoes | table | administrador=arwdDxtm/administrador+
          |          |       | entrelinhas_app=arwd/administrador
   public | revisoes | table | administrador=arwdDxtm/administrador+
          |          |       | entrelinhas_app=arw/administrador
  ```

- **Leitura:**
  - em `conexoes`, o usuário da aplicação lê, grava, altera e apaga (`arwd`). Precisa apagar porque a conexão do WebSocket é removida quando o aluno sai;
  - em `revisoes`, não pode apagar (`arw`): a RN04 é garantida pelo próprio banco.

### 3. Chamada real ao Bedrock (antes do deploy da aplicação)

- **Por que:** o processador só tinha sido testado com dublês.
- **Modelo:** `amazon.nova-lite-v1:0`. É o único modelo de texto da Amazon com chamada direta (*on-demand*) em us-east-2.
- **Como:** chamadas à API Converse com o mesmo prompt do código, enviando só as contagens de palavras, frases e parágrafos.
- **Defeito 1, achado:** 3 respostas inválidas em 3. O modelo devolvia as contagens num bloco de código JSON, nunca os códigos do catálogo. Com o código de então, **todas** as mensagens iriam para a DLQ.
- **Correção (PR #70, `ac18aab`):**
  - a chamada passou a usar *tool use* forçado: uma única ferramenta, cujo esquema só aceita de 1 a 3 códigos de `ESTRUTURA | PARAGRAFOS | FRASES | REVISAO`;
  - a validação no código continua sendo a garantia.
- **Mesmo teste com a correção:** 4 respostas válidas em 4, com cerca de 620 tokens de entrada por chamada.
- **Testes:** 11 de 11 no container `public.ecr.aws/sam/build-python3.12`, inclusive o integrado contra um PostgreSQL 17 descartável.

### 4. Aplicação (stack `entrelinhas`)

- **Como:**
  - `sam build --template-file infra/template.yaml --use-container`;
  - em seguida, `sam deploy` com `--resolve-s3 --capabilities CAPABILITY_IAM CAPABILITY_AUTO_EXPAND --tags projeto=entrelinhas`.
- **Parâmetros:**
  - `DatabaseHost`, `DatabaseName`, `DatabaseUser`, `DatabaseUserArn`, `PrivateSubnets` e `LambdaSecurityGroups` vêm das saídas da `entrelinhas-base`, que têm os mesmos nomes;
  - `BedrockModelArn` = `arn:aws:bedrock:us-east-2::foundation-model/amazon.nova-lite-v1:0`.
- **Resultado:** `CREATE_COMPLETE`, com 39 recursos. As quatro Lambdas na VPC (`ingestao`, `consulta`, `conexao_websocket` e `processador_bedrock`) ficaram nas duas sub-redes privadas, com o security group `GrupoLambdas`.
- **Defeito 2, achado com `curl` depois do deploy:** a API REST só tinha `/saude`.
  - `GET /v1/saude` → 401;
  - `POST /v1/producoes` → 403 `MissingAuthenticationTokenException` (a rota não existia).
- **Causa:**
  - com `DefinitionBody` na `ApiRest`, o SAM só junta os eventos `Api` das funções se `MergeDefinitions` for `true`, e o padrão é `false`;
  - o `DefaultAuthorizer: Cognito` anulava o `security: []` da `/saude`, que o frontend chama sem token.
- **Correção (PR #70, `e9ec777`):**
  - `MergeDefinitions: true`;
  - nenhum autorizador padrão;
  - `Auth: {Authorizer: Cognito}` nos eventos `Submissao` e `Consulta`.

  Antes de aplicar, o template foi traduzido na máquina pelo `samtranslator`, que mostrou as rotas e a autenticação esperadas.
- **Reimplantação:**
  - `sam deploy --no-execute-changeset` gerou a lista de mudanças;
  - a lista só alterava a `ApiRest` (sem substituição) e o estágio `v1`, e trocava o `Deployment`;
  - depois da revisão, ela foi executada: `UPDATE_COMPLETE`.
- **Depois da correção:**

  | Chamada | Resposta |
  |---|---|
  | `GET /v1/saude` | 200, com `Access-Control-Allow-Origin` do CloudFront |
  | `POST /v1/producoes` sem token ou com token falso | 401 |
  | `GET /v1/producoes/{id}` sem token | 401 |
  | `OPTIONS /v1/producoes` (pré-voo CORS) | 200, com os cabeçalhos CORS |

### 5. Site (SPA)

- **Build:** `npm ci` e `npm run build` em `frontend/`, com os valores das saídas da `entrelinhas`:

  | Variável | Saída |
  |---|---|
  | `VITE_API_URL` | `UrlRest` |
  | `VITE_WEBSOCKET_URL` | `UrlWebSocket` |
  | `VITE_COGNITO_CLIENT_ID` | `CognitoClientId` |
  | `VITE_COGNITO_REGION` | `us-east-2` |

  Os valores foram passados como variáveis de ambiente, sem criar arquivo `.env` no repositório. Eles são públicos dentro do site.
- **Testes:** 7 de 7 no container `node:22` (Node 22.23.5).
- **Envio:** 4 arquivos para o bucket `BucketFrontend`, cada um com o tipo do arquivo e uma regra de cache:
  - `index.html` com `no-cache`, para que uma publicação nova apareça na hora;
  - `assets/*` com `max-age=31536000, immutable`, porque o nome muda a cada build;
  - `favicon.svg` com cache de 1 dia.

  O envio usou URLs pré-assinadas geradas pelo AWS MCP. O equivalente em AWS CLI está no README.
- **Cache:** invalidação `/*` no CloudFront, concluída.
- **Verificação:** pelo CloudFront, `/`, `/termo-de-ciencia` e os arquivos de `assets/` respondem 200 com o tipo certo, e o título é "Entrelinhas — Assistente de Escrita".

### 6. Desligamento ao fim da sessão

- **NAT:**
  - change set da `entrelinhas-base` só com `NatLigado=nao`, que remove 3 recursos: o NAT, o IP público e a rota de saída;
  - executado: `UPDATE_COMPLETE`, com o NAT apagado e o IP liberado.
- **Banco:** `stop-db-instance`. Um RDS parado volta a ligar sozinho depois de 7 dias.
- **O que continua cobrando com tudo desligado:**
  - o disco e os backups do RDS;
  - o segredo do Secrets Manager;
  - os logs.

  Lambdas, API Gateway, SQS, SNS e DynamoDB cobram por uso e ficam praticamente em zero parados. As estimativas de custo estão no README.

### Problemas e observações

- **Node da máquina abaixo do exigido:** o projeto pede Node 22.22.2 ou mais novo, e o jsdom 31 não sobe abaixo disso. Com o 22.14, o Vitest falha ao iniciar (`Failed to start forks worker`). O build funciona. Para testar sem atualizar o Node:

  ```powershell
  # na raiz do repositório; o volume /app/node_modules isola as dependências do Linux
  docker run --rm -v "${PWD}\frontend:/app" -v /app/node_modules -w /app node:22 sh -c "npm ci && npx vitest run"
  ```

- **Lint do frontend:** 1 erro antigo, só em teste (`_url` sem uso em `src/api/revisoes.test.ts:30`). Não foi corrigido.
- **Rotas inexistentes:** endereços que não existem no site devolvem um 403 em XML do S3 em vez de uma página "não encontrada". A função `RotasFrontend` só redireciona `/termo-de-ciencia` para o `index.html`; é o comportamento atual do template.
- **Testes da infra sem `boto3` e `psycopg` na máquina:** rode-os no container do SAM:

  ```powershell
  docker run --rm -v "${PWD}:/repo:ro" -w /repo public.ecr.aws/sam/build-python3.12:latest-x86_64 bash -c "pip install -q -r infra/lambdas/requirements.txt && python -m unittest discover -s infra/tests -v"
  ```

- **Cognito:** o pool só aceita usuários criados pelo administrador. Até o fim da sessão, nenhum usuário tinha sido criado.

### Pendências para a próxima sessão

1. Religar o NAT (`NatLigado=sim`) e o banco (`start-db-instance`), o que leva cerca de 10 minutos.
2. Teste ponta a ponta com dados sintéticos:
   - criar dois alunos fictícios no Cognito, com e-mails `@example.com` e sem envio de e-mail;
   - com o aluno A: conectar ao WebSocket, enviar uma redação inventada e medir o tempo até o aviso (latência do evento do S3, decisão D2);
   - ainda com o aluno A, consultar o resultado;
   - confirmar que o aluno B recebe 404 ao tentar ler a redação de A.
3. Conferir que a DLQ está vazia e que os logs das Lambdas não têm erros.
4. Desligar o NAT e o banco de novo.
5. Integrar o PR #70 e o PR desta branch. Depois disso, implantar sempre a partir da `main`.

### Uso de IA

As implantações, os diagnósticos, as correções e este registro foram feitos com Claude Code (Claude Opus 5.5) a pedido de Danilo Galvão, que aprovou cada passo que criava ou alterava recursos na AWS. A revisão é da equipe.

## 26/11/2026: remoção de todos os recursos

**Decisão:** como não haveria teste na mesma noite, Danilo optou por apagar tudo em vez de deixar desligado. Recriar só custa tempo (cerca de 30 minutos) e a repetição do passo do CloudShell.

**Antes de apagar, foi confirmado que não havia dados:**
- o bucket das redações e a tabela de sugestões estavam vazios;
- não havia nenhum usuário no Cognito;
- não havia nenhum grupo de logs, porque as Lambdas nunca rodaram.

### Ordem e resultado

1. **Stack `entrelinhas`:** apagada (`DELETE_COMPLETE`), sem falhas. O mais demorado foi o CloudFront, que precisa ser desativado antes de sair.
2. **Recursos guardados pelo template (`DeletionPolicy: Retain`):** apagados à mão:
   - o bucket do site, com os 4 arquivos publicados;
   - o bucket das redações, vazio;
   - a tabela de sugestões, vazia.
3. **Stack `aws-sam-cli-managed-default`:** o bucket só tinha o pacote do código e duas versões do template enviadas nos deploys. Foi esvaziado e apagado junto com a stack.
4. **Stack `entrelinhas-base`:**
   - as interfaces de rede das Lambdas já tinham sido liberadas, então não foi preciso esperar;
   - o RDS foi apagado mesmo parado, e o segredo da senha saiu junto;
   - o template gerou o snapshot final (`DeletionPolicy: Snapshot`). Como o banco não tinha dados, o snapshot foi apagado.
5. **Inventário final, em us-east-2 e em us-east-1:** não sobrou nenhum destes recursos:
   - stack, Lambda, API REST ou WebSocket;
   - fila, tópico, pool do Cognito ou tabela;
   - bucket do projeto, instância ou snapshot manual do RDS;
   - segredo, VPC fora da padrão ou IP público;
   - distribuição, função ou controle de acesso do CloudFront;
   - Web ACL ou grupo de logs.

### Para recriar

- **Passo a passo:** siga o README desde "Criar os pré-requisitos em uma conta nova".
- **Endereços e IDs:** todos mudam. Refaça o build do site com as saídas novas.
- **Pendências:** as da seção anterior continuam valendo, mas o item 1 passa a ser **recriar as duas stacks e repetir o passo do CloudShell**, em vez de religar o NAT e o banco.
- **CloudShell:** o ambiente em VPC usado no preparo do banco já não ocupava a rede. Se ainda aparecer no console, pode ser apagado, porque a VPC dele não existe mais.

## 27/11/2026: implantação para a demonstração

**Como esta seção foi feita:** a sessão não foi registrada no dia. Esta seção foi reconstruída em 29/11 a partir de quatro fontes:
- os eventos das stacks;
- os logs e as métricas das Lambdas;
- o código implantado, baixado das Lambdas e comparado com os commits;
- a explicação de Danilo sobre a troca de modelo.

O que essas fontes não mostram fica marcado como não verificado. Os horários são de Brasília.

**Objetivo:** recriar o ambiente apagado em 26/11 e apresentar na demonstração de 27/11 a versão atual (PRs #70 e #71) e a prévia da fatia 3 (PR #136, decisão D1).

### Resumo

| Etapa | Resultado |
|---|---|
| 1. Stack de pré-requisitos (`entrelinhas-base`) | Recriada às 15h27, com `NatLigado=sim` |
| 2. Banco preparado pelo CloudShell | Feito. As Lambdas leram e gravaram no banco sem erro |
| 3. Stack `entrelinhas` (versão atual) | Criada às 15h38. Processou 12 redações sem nenhuma falha |
| 4. Stack `entrelinhas-f3` (prévia da fatia 3) | Criada às 16h12. Processou 5 redações. Modelo trocado às 16h40 |
| 5. Teste ponta a ponta | **Parcial** (ver "Resultados") |
| 6. Desligamento | **Não feito** no dia: tudo ficou ligado até 29/11 (ver a próxima seção) |

### Código e parâmetros

- **`entrelinhas-base`:** o mesmo `infra/pre-requisitos.yaml` de 26/11, com os parâmetros padrão.
- **`entrelinhas`:**
  - código da branch `demo/apresentacao-27-11` (commit `67f55c1`, que junta os PRs #70 e #71);
  - modelo `amazon.nova-lite-v1:0`.
- **`entrelinhas-f3`:**
  - código do commit `8815698` (PR #136), com o catálogo `previa-0.1` (16 itens);
  - começou com o `amazon.nova-lite-v1:0`, que às 16h40 foi trocado pelo `mistral.mistral-large-3-675b-instruct` (ver abaixo).
- **Conferência feita em 29/11:** o processador e o `comum.py` implantados nas duas stacks são idênticos aos dos commits citados, a não ser pelo fim de linha. O catálogo implantado também é idêntico ao do commit.
- **Recursos de cada stack de aplicação:** cada uma tem o próprio Cognito, com 2 usuários de teste, além de buckets, filas, tabela e CloudFront próprios. As duas usam o mesmo banco e a mesma rede da `entrelinhas-base`. Os alunos de pools diferentes têm identificadores (`sub`) diferentes, por isso os registros das duas stacks não se misturam.

### Troca de modelo na `entrelinhas-f3`

- **Motivo, segundo Danilo:** o Nova Lite não teve bom desempenho na orientação por trecho, e o Mistral Large 3 se saiu melhor.
- **Evidência nos eventos da stack:** a atualização das 16h40 só alterou o `Processador` e a `ProcessadorRole`, que são os recursos afetados por uma mudança de `BedrockModelArn`.
- **Nos logs:**

  | Modelo | Redações | Respostas fora do formato |
  |---|---|---|
  | `amazon.nova-lite-v1:0` (16h20 a 16h33) | 3 | 1, que virou a orientação de reserva (FA02) |
  | `mistral.mistral-large-3-675b-instruct` (16h41 a 16h43) | 2 | 0 |

- **Amostra:** é pequena demais para comparar modelos. A avaliação do assistente (T94) pede no mínimo 30 pedidos.
- **Privacidade:** pelo Bedrock, os dois modelos rodam dentro da AWS. Segundo a AWS, o Bedrock não usa prompts e respostas para treinar modelos nem os repassa aos provedores. A escolha do modelo ainda precisa entrar no ADR-006 (PR #2).
- **Salvaguarda:** a resposta fora do formato não chegou ao aluno. A conferência determinística a trocou pela orientação de reserva, que é o comportamento esperado.

### Resultados

| Item que faltava verificar (seção de 26/11) | Resultado em 27/11 |
|---|---|
| Lambdas no PostgreSQL real, por IAM | **Funcionou**: ingestão, consulta e processador sem erro de conexão |
| Cadeia S3 → SNS → SQS → processador | **Funcionou**: as 17 redações chegaram ao processador |
| Bedrock chamado de dentro da VPC | **Funcionou**, pelo NAT |
| Gravação no DynamoDB | **Funcionou**: nenhuma falha no processador, e as filas de falhas (DLQ) das duas stacks estavam vazias em 29/11 |
| Aviso pelo WebSocket | **Enviado sem erro** pelo processador. A chegada no navegador não ficou registrada |
| `GET` restrito ao dono | **Não verificado**: os logs não mostram tentativa de leitura por outro aluno |

**Tempos medidos nos logs** (decisões D2 e B10):

| Trecho | Tempo |
|---|---|
| Ingestão (`POST`) | 0,5 a 2,6 s |
| Do fim da ingestão ao início do processador (evento do S3, SNS e SQS) | 0,4 a 2,8 s |
| Processador, com a chamada ao modelo | 1,7 a 5,0 s |
| Do envio ao resultado gravado | cerca de 3 a 10 s |

Os valores mais altos coincidem com partidas a frio, que somaram cerca de 1 s de inicialização.

### Problemas e observações

- **Partida a frio na VPC:** a primeira conexão ao banco depois de um tempo parada demorou mais. Por isso o commit `8815698` subiu o `connect_timeout` para 10 s.
- **Reconexão sem fim do WebSocket (defeito, ainda sem registro; próximo número: DEF-002):**
  - **causa:** a tela de escrita (`frontend/src/pages/Escrita.tsx`) reconecta a cada 15 s, sem limite e sempre com o mesmo access token, que vence em 1 h;
  - **efeito:** uma aba do site da `entrelinhas` ficou aberta depois da demonstração. Entre cerca de 17h de 27/11 e 10h de 29/11, ela gerou 9.128 chamadas ao autorizador, todas recusadas (`Unauthorized`), num ritmo de cerca de 220 por hora;
  - **custo:** irrisório, mas a falha enche os logs e mostra que o frontend não renova a sessão;
  - **correção sugerida:** renovar o token com o refresh token do Cognito, ou parar depois de uma recusa e pedir novo login, com espera crescente entre as tentativas.
- **Recursos ligados depois da demonstração:** o NAT e o banco não foram desligados ao fim da sessão (ver a próxima seção).

### Uso de IA

A reconstrução desta seção, em 29/11, foi feita com Claude Code (Claude Opus 5.5) a pedido de Danilo Galvão, a partir dos dados da conta. A revisão é da equipe.

## 29/11/2026: inventário e desligamento

**Inventário, antes de qualquer mudança:**
- **us-east-2:** as quatro stacks (`entrelinhas-base`, `aws-sam-cli-managed-default`, `entrelinhas` e `entrelinhas-f3`) estavam ligadas havia cerca de 44 horas, com o NAT, o IP público e o banco em funcionamento.
- **CloudFront:** duas distribuições, uma de cada stack de aplicação.
- **us-east-1:** a política da conta nega a listagem da maioria dos serviços. Não havia nenhum grupo de logs.
- **Custo estimado do período:** cerca de US$ 3, quase todo do NAT. A estimativa vem da tabela de preços, não da fatura.

**Decisão de Danilo:** desligar sem apagar.

**Como:**
- **NAT:**
  - change set da `entrelinhas-base` gerado com o template já implantado (`--use-previous-template`), mudando só `NatLigado=nao`;
  - a lista removia apenas 3 recursos: `GatewayNat`, `IpNat` e `RotaSaidaNat`;
  - executado: `UPDATE_COMPLETE`, com o NAT apagado e o IP liberado.
- **Banco:** `stop-db-instance`, até o estado `stopped`. A AWS CLI usada não tem `aws rds wait db-instance-stopped`, então o estado foi consultado em laço.

**Situação depois:**
- **O que ficou criado:** as stacks `entrelinhas` e `entrelinhas-f3`, com os usuários de teste e as redações e sugestões sintéticas.
- **O que funciona:** sem NAT e com o banco parado, os sites abrem, mas os envios não funcionam.
- **O que continua cobrando:** o disco do banco, o segredo e os logs, cerca de US$ 0,10 por dia.
- **Atenção:** o banco volta a ligar sozinho por volta de **06/12/2026**.

### Pendências

1. Integrar o PR #136, que já inclui os PRs #70 e #71, e passar a implantar a partir da `main`.
2. Registrar e corrigir o defeito da reconexão do WebSocket.
3. Completar o teste ponta a ponta:
   - a chegada do aviso pelo WebSocket no navegador;
   - o 404 para o aluno B ao ler a redação do aluno A.
4. Registrar o modelo no ADR-006 e fazer a avaliação da T94 com o modelo escolhido.
5. Decidir se a stack `entrelinhas` continua, já que a `entrelinhas-f3` tem a versão mais nova.
6. Antes de 06/12, decidir entre parar o banco de novo e apagar tudo.

### Uso de IA

O inventário, o desligamento e este registro foram feitos com Claude Code (Claude Opus 5.5) a pedido de Danilo Galvão, que aprovou o desligamento. A revisão é da equipe.

## 02/12/2026: ambiente `dev` e preparação da entrega contínua

**Como esta seção foi feita:** a sessão não foi registrada no dia. Esta seção foi reconstruída em 03/12 a partir de três fontes:
- os eventos das stacks e do banco;
- as anotações da sessão;
- o estado do banco `entrelinhas_hml`, conferido em 03/12.

Os horários são de Brasília.

**Objetivo:** pôr no ar a escrita processual completa (PR #149, migrações `001` a `003`) para a entrega de 03/12 e preparar o deploy por tag (PR #145).

### Resumo

| Horário | Etapa | Resultado |
|---|---|---|
| 21h45 | NAT ligado na `entrelinhas-base` (change set só com `NatLigado=sim`) e banco religado | Stack em `UPDATE_COMPLETE` às 21h47; o banco voltou no mesmo minuto |
| — | Bancos `entrelinhas_dev` e `entrelinhas_hml` preparados pelo `preparar-banco.sh` no CloudShell em VPC (um banco por ambiente, #152) | Feito. Em 03/12, o `entrelinhas_hml` já tinha todas as tabelas. O horário não ficou registrado |
| 22h03 | Stack `entrelinhas-dev` criada pelo `implantar.sh dev`, com o Mistral Large 3 | `CREATE_COMPLETE`. A conferência do change set apontou 65 mudanças, nenhuma em recurso de dados com risco |
| 22h26 e 22h40 | `entrelinhas-dev` atualizada | `UPDATE_COMPLETE` nas duas. Elas vieram logo depois dos merges do #158 (DEF-004) e do #159, mas o código implantado não foi comparado com os commits |
| 22h41 | Stack `entrelinhas-entrega` criada (provedor OIDC e papéis do GitHub, T105) e tag `v2.0.0` enviada | `CREATE_COMPLETE`. O deploy da tag ficou esperando a aprovação do ambiente `hml` |

Também foram feitos, sem horário registrado:
- a publicação do site da `entrelinhas-dev`;
- a criação de dois usuários sintéticos `@example.com`, um no grupo `professores` e outro no grupo `estudantes`;
- os alvos do monitoramento (PR #155), gerados para a `entrelinhas-dev` às 00h41 de 03/12.

### Resultados

**Teste ponta a ponta pela API na `entrelinhas-dev`:**
- **O roteiro:** fica fora do repositório e usa os dois usuários sintéticos. Cobre:
  - login;
  - turma, matrícula e atividade;
  - recusa antes do termo e aceite do termo;
  - etapas e versões;
  - pedido de apoio respondido pelo Bedrock;
  - recusa do pedido de escrita;
  - indicadores e acompanhamento do professor;
  - as respostas 401, 403 e 400 nos casos esperados.
- **Resultado:** 23 de 24 verificações em cada rodada. A única falha é do próprio roteiro: o termo já tinha sido aceito numa rodada anterior.
- **Tempo do pedido de apoio:** cerca de 8 s.
- **DEF-003:** as rotas sem token responderam 401, o que confirma a correção na AWS.

**O que não foi conferido:** o aviso pelo WebSocket no navegador.

### Uso de IA

O deploy, o teste e esta reconstrução foram feitos com Claude Code (Claude Opus 5.5) a pedido de Danilo Galvão. A revisão é da equipe.

## 03/12/2026: primeiro deploy pela pipeline (`hml`)

Os horários são de Brasília.

**Objetivo:** implantar a tag `v2.0.0` (commit `11020b0`) no ambiente `hml` pelo GitHub Actions (`deploy.yml`, PR #145), com aprovação manual, OIDC e smoke test.

### Antes do deploy

- **Inventário:**
  - NAT e banco ligados desde 02/12;
  - `entrelinhas-dev` no ar, com `GET /saude` em 200 e o site respondendo;
  - `entrelinhas-entrega` criada;
  - o deploy da `v2.0.0` esperando aprovação havia cerca de 15 h.
- **Banco de `hml`:**
  - o `preparar-banco.sh entrelinhas-base entrelinhas_hml` rodou no CloudShell em VPC, com o repositório clonado na própria tag `v2.0.0`;
  - o banco já existia, e as migrações `001` a `003` não tinham nada a criar;
  - as permissões conferem com a RN04: as versões não podem ser apagadas, e o `DELETE` vale só em `conexoes`.

### Resumo

| Tentativa | Horário | Resultado | Causa e correção |
|---|---|---|---|
| 1 | 13h43 | Falhou no passo de credenciais: `Not authorized to perform sts:AssumeRoleWithWebIdentity`. Nada foi criado na AWS | O repositório usa o **sujeito imutável** do OIDC do GitHub. O `sub` do token é `repo:dono@id/repo@id:environment:hml`, e a política esperava `repo:dono/repo:environment:hml`. **Correção:** parâmetro `PrefixoSujeito` (PR #162), aplicado à `entrelinhas-entrega` às 13h50 por um change set revisado, que só mudou a política de confiança |
| 2 | cerca de 13h50 | Credenciais OK. A criação da `entrelinhas-hml` falhou às 13h53 no `ProcessadorRole`, e o rollback terminou em `ROLLBACK_FAILED` às 13h56 | O `PapelExecucao` não podia anexar a `AWSLambdaSQSQueueExecutionRole`, que o SAM põe no papel do processador por causa do evento SQS. No rollback, o `Deny` de `cognito-idp:DeleteUserPool` (RN04) impediu apagar o Cognito. **Correção:** política incluída na lista (PR #163), aplicada à `entrelinhas-entrega` às 14h01 |
| 3 | 14h07 | **Sucesso.** `entrelinhas-hml` em `CREATE_COMPLETE` às 14h11, com 65 recursos. Site publicado e smoke test aprovado | — |

**Limpeza entre a tentativa 2 e a 3,** feita por um administrador:
1. **Conferência:** tudo o que sobrou estava vazio. O Cognito tinha 0 usuários, os 2 buckets 0 objetos e as 2 tabelas 0 itens.
2. **Cognito:** apagado à mão.
3. **Stack:** a primeira exclusão terminou em `DELETE_FAILED`, porque o CloudFormation tenta apagar o Cognito mesmo já removido, e o `Deny` barra a chamada antes. A segunda, com `--retain-resources Identidade`, funcionou.
4. **Buckets e tabelas:** os que o `Retain` tinha deixado para trás foram apagados. O bucket das redações tem nome fixo e faria a nova criação falhar.

### Resultados

**Smoke test (`infra/scripts/teste_fumaca.py`), 7 de 7 verificações OK:**
- `GET /saude` responde 200;
- `POST` sem token é recusado;
- `POST` do aluno devolve 202 com o id;
- `GET` sem token é recusado;
- `GET` de outro aluno devolve 404;
- a revisão traz de 1 a 3 orientações;
- `GET` de outro aluno continua em 404 com o resultado pronto.

O site de `hml` respondeu 200 na página inicial e na `/termo-de-ciencia`.

**Evidência:** a execução do workflow guarda as três tentativas, com a aprovação do ambiente `hml`.

**O que não foi conferido:** o aviso pelo WebSocket e o uso do site no navegador. O Cognito de `hml` não tem usuários, porque o smoke test apaga os dele no fim.

### Problemas e observações

- **O `Deny` que protege os dados também trava o rollback.** Qualquer falha na **criação** de uma stack de aplicação pelo papel de execução termina em `ROLLBACK_FAILED` e exige a limpeza à mão descrita acima. O passo a passo está em `docs/operacao/deploy-continuo.md`, seção 5.
- **A lista de políticas gerenciadas do papel de execução precisa acompanhar o template.** O SAM acrescenta algumas sozinho. Hoje são três: a de execução básica, a de VPC e a de fila SQS.
- **Os PRs #162 e #163 foram integrados sem revisor,** com a CI verde, a pedido de Danilo, por causa do prazo da entrega.

### Situação ao fim

- **Stacks:**
  - `entrelinhas-base`, com NAT e banco **ligados**;
  - `entrelinhas-dev` e `entrelinhas-hml`, no ar;
  - `entrelinhas-entrega`;
  - `entrelinhas` e `entrelinhas-f3`, as antigas, da demonstração de 27/11;
  - `aws-sam-cli-managed-default`.
- **Custo parado:** cerca de US$ 1,6 por dia, estimativa de 29/11, quase todo do NAT. A `entrelinhas-hml` só cobra pelo uso.

### Pendências

1. Desligar o NAT e parar o banco depois da apresentação de 07/12, se nenhum ambiente estiver em uso.
2. Conferir o aviso pelo WebSocket no navegador.
3. Decidir o destino das stacks `entrelinhas` e `entrelinhas-f3`.
4. Revisar os PRs #162 e #163.
5. Se `hml` for usado na demonstração, criar nele os usuários de teste.

### Uso de IA

O diagnóstico, as correções, os change sets, a limpeza e este registro foram feitos com Claude Code (Claude Opus 5.5) a pedido de Danilo Galvão. Ele aprovou cada mudança na conta e o deploy no ambiente `hml`. A revisão é da equipe.
