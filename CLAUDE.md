# Assistente de Escrita Processual — Grupo 8

Trabalho da disciplina **Manutenção de Software** (UFG, 6º semestre). Prova de conceito (POC 2.2) de uma plataforma em que o estudante escreve o próprio texto e uma IA **orienta sem escrever**, enquanto o professor acompanha o processo (versões, interações, evolução).

**Equipe:** Danilo Galvão, Enzo Machado, Felipe Nunes, Luiz Augusto Godinho.
**Idioma:** todo o conteúdo (documentos, código, commits, issues) é em português do Brasil.

## Estrutura do repositório

Monorepo com quatro pastas principais:
- `frontend/`: SPA em React + TypeScript (nome de produto na interface: "Entrelinhas");
- `infra/`: o que vai para a AWS:
  - templates: AWS SAM da aplicação, pré-requisitos (rede e PostgreSQL) e papéis OIDC da entrega;
  - Lambdas em Python;
  - migrações SQL;
  - scripts de preparo do banco, de implantação e de publicação do site;
  - testes;
- `monitoring/`: Prometheus, *blackbox exporter* e Grafana em Docker Compose (PR #155), rodando na máquina de quem monitora;
- `docs/`: documentos do projeto.

Não existe pasta `backend/`: o backend Java/Spring Boot foi removido do `main` em 11/11/2026.

Há dois workflows em `.github/workflows/`:
- **`ci.yml`** (PR #134): roda em todo PR e em push na `main`, com três jobs:
  - frontend: lint, testes, cobertura e build;
  - Python: ruff, bandit, testes e cobertura, contra um PostgreSQL 16 temporário com as migrações e as permissões reais (#149);
  - infra: `sam validate --lint`.

  Ele não usa credenciais da AWS.
- **`deploy.yml`** (PR #145): roda só com tag `vX.Y.Z` na `main`, ou à mão. Ele espera a aprovação do ambiente `hml` do GitHub, assume o papel da AWS por OIDC (stack `entrelinhas-entrega`) e faz o deploy, a publicação do site e o *smoke test*.

Organização de `docs/`:
- `referencias/`: material externo ou apresentado, somente leitura;
- `ers/`: uma subpasta por versão da ERS;
- `plano/`: uma subpasta por versão do plano;
- `arquitetura/`: design de 19/11/2026 e, em `adr/`, os ADRs;
- `dados/`: arquitetura de dados, modelo ER com dicionário, e migrações com rollback (PRs #153 e #154);
- `operacao/`: guia do deploy contínuo (o runbook e o guia de rollback estão nos PRs #146 e #144, ainda abertos);
- `manutencao/`: processo de manutenção e registros DEF-nnn e MUD-nnn;
- `conformidade/`: matrizes de conformidade das disciplinas do 6º período;
- `gestao/`: backlog das tarefas T66–T124.

Versões antigas não são apagadas nem sobrescritas.

| Arquivo | O que é | Situação |
|---|---|---|
| `docs/arquitetura-aluno-processamento.png` | Diagrama da arquitetura AWS (fluxo do aluno e processamento assíncrono) | **Arquitetura vigente** |
| `infra/README.md` | Fluxo, contrato da API, pré-requisitos, deploy e limitações operacionais | Descreve a implementação atual |
| `infra/template.yaml` | Template AWS SAM com todos os recursos da stack | Fonte da infraestrutura |
| `infra/pre-requisitos.yaml` | Template CloudFormation da stack de pré-requisitos (`entrelinhas-base`): VPC, NAT que liga e desliga (`NatLigado`) e PostgreSQL com autenticação IAM | Fonte dos pré-requisitos |
| `infra/registro-implantacao.md` | Registro datado de cada implantação e teste na conta AWS: o que foi feito, como, resultado e evidência | Uma seção por sessão; as anteriores não são alteradas |
| `frontend/README.md` | Execução do frontend, variáveis `VITE_*` e contrato utilizado | Descreve a implementação atual |
| `docs/arquitetura/modelo-de-dados-e-api.md` | Design: modelo de dados, contrato da API, fluxo do apoio e fatias de implementação | Aceito como base em 19/11/2026, aberto a mudanças; decisões D1–D5 tomadas em 19/11/2026 (seção 8): texto entra e saída fechada em catálogo, gatilho em `pedidos/` no S3, turmas na fatia 1, tabela `Interacoes` no DynamoDB, comparação no servidor |
| `docs/arquitetura/adr/ADR-010-reengenharia-serverless-python.md` | ADR-010: saída do monólito Java/Spring para AWS SAM com Lambdas em Python, com persistência em Python e alternativas descartadas | **Aceito** em 19/11/2026; integrado em 30/11/2026 (PR #131) |
| `docs/arquitetura/adr/ADR-011-persistencia-poliglota.md` | ADR-011: PostgreSQL (fonte da verdade), S3 (conteúdo) e DynamoDB (respostas), com *claim-check* | **Proposto**; integrado em 03/12/2026 (PR #154, issue #81) |
| `docs/dados/` | `arquitetura-de-dados.md`, `modelo-er-e-dicionario.md` (todas as colunas das migrações `001`–`003`, com dado pessoal marcado) e `migracoes-e-rollback.md` (refatorações de banco, reversão, snapshot) | Descreve a implementação atual; T74 (#80) e T75 (#81) |
| `docs/manutencao/` | `processo-de-manutencao.md` (PR #132) e os registros `DEF-001-health-check-frontend.md` (corretiva, PR #133), `DEF-003-rotas-e-permissoes-escrita.md` (corretiva, PR #151) e `MUD-001-reengenharia-serverless.md` (adaptativa, PR #131). O DEF-004 só tem issue (#157) e PR (#158) | Processo em uso; ajustes do texto na issue #139 |
| `docs/operacao/deploy-continuo.md` | Como funciona e como preparar o deploy por tag (OIDC, ambiente `hml`, migrações antes) | Em uso desde a `v2.0.0` |
| `monitoring/README.md` | Disponibilidade e latência da API pelos Golden Signals (Prometheus e Grafana), sonda da rota protegida | Funciona contra a `entrelinhas-dev` (03/12/2026) |
| `docs/conformidade/01-manutencao-de-software.md`, `02-software-para-persistencia-de-dados.md` e `03-implantacao-e-entrega-de-software.md` | Matrizes de conformidade do projeto com as três disciplinas, com lacunas e TODO (T-M, T-P e T-I) | Reavaliadas sobre a `main` em 30/11/2026 (PRs #68 e #147); rascunho para a equipe |
| `docs/gestao/backlog-pendente.md` | Backlog T66–T124: proposta de 25/11/2026 e índice entre tarefas, requisitos e conformidade | Integrado em 30/11/2026 (PR #69). O estado de cada tarefa fica nas issues #72–#130, não no documento |
| `docs/referencias/POC 2.2. Assistente de escrita processual.pdf` | Enunciado da POC: risco moderado, hipótese, salvaguardas, requisitos de dados e métricas de saída | Fonte externa (não editar) |
| `docs/referencias/AssistentedeEscritaProcessual_2.pdf` | Slides apresentados ao stakeholder (linguagem não técnica) | Referência |
| `docs/ers/v1.0/ESPECIFICAÇÃO DE REQUISITOS DE SOFTWARE – ERS GRUPO 8.pdf` | ERS v1.0 original: RF01–RF15, RN01–RN06 | Superada pela v2 |
| `docs/ers/v2/ERS-Grupo8-v2.md` | ERS v2.0 revisada; **o `.md` é a fonte** | Base de requisitos; em revisão pela equipe |
| `docs/ers/v2/ERS-Grupo8-v2.docx` | Versão Word gerada a partir do `.md` (capa, sumário, A4) | Regerar sempre que o `.md` mudar |
| `docs/plano/v1.1/PDS_Assistente_Escrita_Processual_v1.1.docx` | Plano mestre v1.1 editável (Word) | Base para a v1.2; não editar |
| `docs/plano/v1.1/Plano_Mestre_Assistente_Escrita_Processual_v1.1.pdf` | PDF do plano mestre v1.1 (processo, arquitetura, stack, cronograma, qualidade, riscos) | Superado pela v1.2 |
| `docs/plano/v1.2/decisoes-plano-v1.2.md` | Decisões B1–B12 e registro das mudanças aplicadas no plano v1.2 (seção E) | B5 e B10 pendentes |
| `docs/plano/v1.2/plano-mestre-v1.2.md` | Plano mestre v1.2, enriquecido com a ERS v2; **o `.md` é a fonte** (diagramas em Mermaid) | Vale para processo, cronograma e qualidade; **arquitetura e stack superadas** pela implementação |
| `docs/plano/v1.2/plano-mestre-v1.2.docx` | Versão Word gerada a partir do `.md` (diagramas renderizados, sumário, tabelas largas em paisagem) | Regerar sempre que o `.md` mudar |

O texto da POC é curto. O documento complementar dela é https://www.gov.br/mec/pt-br/escolas-conectadas/arquivos/ia-basica.pdf.

## Hipótese e regras centrais

- **Hipótese da POC:** acompanhar a escrita por etapas desenvolve autoria e autorregulação sem gerar dependência nem plágio assistido.
- **Métricas:** qualidade da produção final, autonomia progressiva (redução do apoio solicitado ao longo das atividades) e originalidade verificada.
- **Regras que não se negociam:** a IA não escreve, não reescreve, não completa nem parafraseia o texto do aluno (RN01/RN02); o histórico de versões nunca é apagado (RN04); indicadores não viram nota, ranking ou vigilância (RN05); a similaridade apenas apoia a avaliação, e quem decide sobre originalidade é o professor (RN06).

## Fatos confirmados pela equipe (não mudar sem aprovação)

- Prazo de **6 semanas** até a entrega final; quatro integrantes.
- Frontend em **React + TypeScript**.
- Assistente baseado em **LLM acessado por API externa** (decisão B1, 29/10/2026, que substitui o "LLM local" do plano v1.1). Na implementação, o provedor é o **AWS Bedrock** (API Converse; o modelo é informado no deploy pelo parâmetro `BedrockModelArn`). A comparação prevista no spike T07 não foi feita. O PR #2, com a versão antiga do ADR-006, foi fechado em 29/11/2026; o ADR-006 vai ser reescrito num PR novo, em `docs/arquitetura/adr/` (issue #73, T67). Valem três cuidados:
  - nunca enviar nome ou outros identificadores do aluno à API;
  - usar provedor que não treine com os dados;
  - o termo de ciência (RF21) informa o processamento externo.
- Persistência e acesso a dados em **Python**, nas Lambdas (`psycopg` e `boto3`), **sem Java** (decisão de Danilo em 19/11/2026). Ela substitui a exigência de Java do enunciado e do plano e já está aprovada, sem consulta pendente ao professor. O registro é o ADR-010 (`docs/arquitetura/adr/`, aceito), com a MUD-001, integrados em 30/11/2026 pelo PR #131 (issue #72, T66).
- Similaridade (RF15) compara a produção com **textos internos** (outras produções da atividade) e com as **respostas do assistente** (decisão B2). Base externa e serviço antiplágio ficam como evolução futura (*Won't* nesta entrega), mesmo os stakeholders tendo citado produção externa.

## Arquitetura vigente (implementada)

A arquitetura e o design já iniciados no repositório são os permanentes, mesmo onde diferem do plano v1.2 (decisão informada por Danilo em 16/11/2026; o registro é o ADR-010, aceito e integrado em 30/11/2026). O diagrama `docs/arquitetura-aluno-processamento.png` é a referência. Ela substitui o "SPA + monólito modular Spring Boot" do plano.

- **Estilo:** serverless, assíncrono e orientado a eventos, na AWS, com a infraestrutura definida em AWS SAM (`infra/template.yaml`).
- **Frontend:** SPA React 18 + TypeScript, com Vite, Vitest, Testing Library, ESLint e `wouter` para rotas; Node.js 22.22.2 ou superior. É publicada em um bucket S3 privado e entregue pelo CloudFront.
- **Autenticação:**
  - Amazon Cognito com JWT; os usuários são criados pelo administrador.
  - O perfil vem dos grupos `professores` e `estudantes`. Quem não está em grupo nenhum é tratado como estudante.
  - A API REST usa o autorizador Cognito (ID token no cabeçalho `Authorization`), declarado em cada rota no `template.yaml`. A `GET /saude` fica aberta.
  - Não há autorizador padrão: toda rota nova precisa declarar `Auth: {Authorizer: Cognito}` no evento. O teste `infra/tests/test_template.py` falha se alguma ficar sem (DEF-003).
  - O WebSocket usa um autorizador Lambda (access token no parâmetro `token`).
- **API:**
  - **REST, estágio `v1`:** `GET /saude`, o fluxo inicial (`POST /producoes`, `GET /producoes/{id}`) e as 23 rotas da escrita processual (#149). São elas:
    - `/eu` e `/eu/termo`;
    - `/turmas` e `/turmas/{id}/estudantes`;
    - `/atividades`, `/atividades/{id}`, `/atividades/{id}/producoes` e `/atividades/{id}/acompanhamento`;
    - em `/producoes/{id}`: versões, etapa, submissão, comparação, colagens, apoios e indicadores.
  - **WebSocket:** `$connect` e `$disconnect`.
- **Lambdas (Python 3.12, em `infra/lambdas/`):**
  - `ingestao` (escritas) e `consulta` (leituras) repassam as rotas novas para o módulo `escrita.py`. Nele, cada rota é uma função registrada numa tabela de despacho `(método, recurso)` (#159). O teste do template garante que a tabela e o `template.yaml` têm as mesmas rotas;
  - também há `conexao_websocket`, `autorizador` e `processador_bedrock`;
  - `comum.py` concentra a conexão com o PostgreSQL (autenticação IAM e TLS) e a resposta JSON, que serializa os `Decimal` do DynamoDB (DEF-004).
  - Falha inesperada vira 503 e fica no log com a rota, o tipo e o `sqlstate`, sem dados pessoais.
- **Dados** (persistência poliglota, ADR-011; dicionário em `docs/dados/modelo-er-e-dicionario.md`):
  - **S3 versionado:** cada versão do texto fica em `producoes/{id}/conteudo.json` (planejamento e texto) e cada pedido de apoio em `pedidos/{id_producao}/{id_interacao}.json`. O fluxo inicial usa `redacoes/<id>.txt`. Só `pedidos/` e `redacoes/` disparam o processamento.
  - **RDS PostgreSQL**, privado, com um banco por ambiente (`entrelinhas_dev`, `entrelinhas_hml`) na mesma instância (#152):
    - **migração `001`:** `revisoes` e `conexoes`;
    - **migração `002`:** `usuarios`, `turmas`, `matriculas`, `atividades`, `producoes`, `versoes`, `transicoes_etapa`, `colagens` e `interacoes`;
    - **migração `003`:** tabela de referência `etapas` e chaves estrangeiras das etapas e das versões citadas;
    - **aplicação:** o `infra/scripts/preparar-banco.sh <base> <banco>` cria o banco, aplica as migrações e configura o usuário da aplicação, num CloudShell em VPC. A reversão da `003` fica em `infra/migrations/reverter/`;
    - **permissões (RN04):** o usuário da aplicação só tem `SELECT`/`INSERT` em `versoes`, `transicoes_etapa` e `colagens`. Em `revisoes`, não tem `DELETE`. Em `interacoes`, só altera as colunas de resultado; em `conexoes`, só a coluna `aluno_sub`; e só lê `etapas`.
  - **DynamoDB:** `Interacoes` (`id_producao` + `id_interacao`) guarda o pedido e as orientações. `Sugestoes` guarda o fluxo inicial.
- **Fluxo da escrita:**
  1. o professor cria turma e atividade e matricula o estudante por e-mail, com o consentimento do responsável;
  2. o estudante aceita o termo e escreve em quatro etapas (Planejar, Escrever, Revisar, Reescrever). O salvamento automático roda a cada minuto, e a troca de etapa e a submissão geram versões marcadas;
  3. o pedido de apoio grava a versão e o índice no PostgreSQL e o pedido em `pedidos/`;
  4. o S3 publica o evento no SNS, que entrega à fila SQS (com DLQ);
  5. o processador consulta o Bedrock, grava as orientações no DynamoDB e conclui a interação no PostgreSQL;
  6. o estudante é avisado pelo WebSocket e lê o resultado pela API. Sem WebSocket, o frontend consulta a cada 10 segundos;
  7. o professor acompanha as produções e os indicadores.
- **Defesa da RN01/RN02 (prévia da fatia 3, decisão D1, PR #136):** a saída do modelo é fechada em catálogo.
  - **O que vai ao modelo:**
    - o texto do aluno, numerado por parágrafo e frase;
    - o pedido do aluno, como dado e não como instrução;
    - o contexto da atividade;
    - o catálogo de orientações (`infra/lambdas/processador_bedrock/catalogo.json`).

    Não vai nenhum nome, e-mail ou identificador do aluno. E-mail, CPF e telefone que aparecerem no texto são trocados por `[dado omitido]`.
  - **Pedido para a IA escrever** ("escreva", "faça"… "por mim"/"uma conclusão"…): é recusado antes de chamar o modelo, com a orientação `RECUSA_AUTORIA` (categoria `PEDIDO_DE_ESCRITA`).
  - **O que volta:** por *tool use* forçado, de 1 a 3 códigos do catálogo, cada um com o parágrafo e, se for o caso, a frase.
  - **A conferência determinística no código:**
    - recusa a resposta com código fora do catálogo ou posição inexistente;
    - descarta itens em posição incoerente (por exemplo, introdução fora do primeiro parágrafo);
    - descarta o item que trata de uma frase e vem sem ela;
    - transforma resposta fora do formato na orientação de reserva (FA02), sem mostrar o que o modelo escreveu.
  - **O que o aluno lê:** só o texto do catálogo, com a localização e o início do próprio trecho (até 12 palavras).

  A garantia final é essa validação, não o prompt nem o esquema. Sem o *tool use*, o modelo ignorava o prompt (achado no primeiro deploy). Até o PR #136, o modelo recebia só as contagens de palavras, frases e parágrafos e devolvia um entre quatro códigos genéricos.

  O pedido do aluno, a tabela `Interacoes` e o painel de apoio entraram com o #149. O catálogo ainda é a versão `previa-0.1`, um rascunho que depende da revisão da T89 (ver `docs/arquitetura/modelo-de-dados-e-api.md`, seção 7).
- **Versões:** cada produção tem uma chave no S3 (`producoes/{id}/conteudo.json`), e cada salvamento é uma versão nova do objeto, indexada em `versoes`. O histórico vem do servidor; o frontend não usa mais `sessionStorage`.
- **Diferenças entre o diagrama e o código:**
  - Route 53 e domínio próprio não estão configurados;
  - turmas e atividades não têm edição nem exclusão, só criação e consulta.
- **Implantação:**
  - fica na região `us-east-2`, a única do projeto AWS;
  - **stacks:**
    - `entrelinhas-base` (pré-requisitos): criada primeiro e apagada por último;
    - `entrelinhas-dev`: implantada à mão com `bash infra/scripts/implantar.sh dev`, que confere o change set e recusa substituir ou apagar recursos com dados;
    - `entrelinhas-hml`: implantada pela pipeline, com tag `v*`. A `v2.0.0` entrou em 03/12/2026 na terceira tentativa, com o smoke test em 7/7. O Cognito de `hml` não tem usuários, porque o smoke test apaga os dele;
    - `entrelinhas-entrega`: provedor OIDC e papéis do GitHub. Duas condições que travaram o primeiro deploy:
      - o papel de entrega aceita o **sujeito imutável** do OIDC (`repo:dono@id/repo@id`), pelo parâmetro `PrefixoSujeito` (#162);
      - o papel de execução só anexa as políticas gerenciadas da lista do `iam:AttachRolePolicy`, e a lista inclui a `AWSLambdaSQSQueueExecutionRole` (#163). Política nova no template exige atualizar essa stack antes;
    - `entrelinhas` e `entrelinhas-f3`: da demonstração de 27/11, com o banco `entrelinhas` e o código antigo. Falta decidir quando apagá-las;
  - **tags:** `1.0.0` (27/11/2026) e `v2.0.0` (02/12/2026, `11020b0`). A pipeline só aceita o prefixo `v`;
  - no primeiro deploy, o modelo foi o `amazon.nova-lite-v1:0`, o único modelo de texto da Amazon com chamada direta (*on-demand*) na região;
  - na demonstração de 27/11/2026, a prévia da fatia 3 rodou numa terceira stack, `entrelinhas-f3`, que usa a mesma base. O Nova Lite não teve bom desempenho na orientação por trecho, e Danilo trocou o modelo pelo `mistral.mistral-large-3-675b-instruct` (também com chamada direta na região), que se saiu melhor. A escolha ainda precisa entrar no ADR-006 (issue #73) e passar pela avaliação da T94 (issue #100);
  - o estado e os resultados de cada implantação ficam em `infra/registro-implantacao.md`.

## Propostas do plano mestre (valem até virar ADR ou mudança aprovada)

Continuam valendo as propostas de processo. As de arquitetura e stack do plano v1.2 (Spring Boot, JPA, Flyway, Spring Security com sessão, Spring AI, Docker Compose) foram superadas pela seção acima.

- **Processo:** iterativo, baseado em Scrum, com sprints de 1 semana e quadro Kanban (WIP ≤ 4 em desenvolvimento e ≤ 4 em revisão). Marcos M1–M6, um por semana. Cronograma relativo (Semana 1–6, dias D1–D5), porque D0 ainda não foi definido.
- **Áreas e revisão em anel:** A = Requisitos/Produto/Qualidade (Product Owner), B = Frontend, C = Backend/API/Assistente, D = Persistência/Dados/Infra. Anel de revisão A→B→C→D→A; o autor nunca aprova o próprio trabalho. Ainda falta definir quem fica em cada área (tarefa T01).
- **Similaridade:** contenção de n-gramas de palavras (n = 5), sem veredito de plágio. Ainda não implementada; falta definir onde ela entra na arquitetura vigente.
- **Versões:** o princípio continua sendo a imutabilidade (RN04), com o progresso calculado a partir das versões. O mecanismo combina duas camadas: o índice `versoes`, que só aceita inserção pela aplicação, e o versionamento do S3 para o conteúdo.

## Comandos

```powershell
# infra (na raiz do repositório)
python -m unittest discover -s infra/tests -v
sam validate --lint --template-file infra/template.yaml --region <regiao>
bash infra/scripts/preparar-banco.sh entrelinhas-base entrelinhas_dev   # no CloudShell em VPC
AWS_PROFILE=<perfil> bash infra/scripts/implantar.sh dev                  # Git Bash, WSL ou Linux, com Docker
AWS_PROFILE=<perfil> bash infra/scripts/publicar-site.sh entrelinhas-dev

# monitoramento (na raiz)
bash monitoring/configurar-alvos.sh entrelinhas-dev
GRAFANA_ADMIN_PASSWORD='<senha>' docker compose -f monitoring/compose.yaml up -d

# frontend (em frontend/)
npm ci
npm run dev
npm test
npm run lint
npm run build
```

Os testes da infra usam dublês dos serviços AWS e não substituem o teste integrado na conta. Os de banco (`test_escrita_integrada.py`, `test_migracoes.py`) só rodam com `TEST_POSTGRES_DSN` e `TEST_APP_ROLE`, como na CI. Sem eles, são pulados. Sem `boto3`, `psycopg` e `pyyaml` na máquina, rode-os num container `python:3.12-slim` com um `postgres:16-alpine`, ou no `public.ecr.aws/sam/build-python3.12`. Se o Node for anterior ao 22.22.2, os testes do frontend nem chegam a iniciar; rode-os no container `node:22`.

O deploy cria recursos cobrados. O PostgreSQL e a rede vêm da stack de pré-requisitos (`infra/pre-requisitos.yaml`), e o modelo Bedrock é informado no deploy. Ao fim de cada sessão de teste, desligue o NAT e pare o RDS (ver `infra/README.md`).

## Convenções

- **IDs:**
  - RF01–RF15 e RN01–RN06 mantêm a numeração da ERS original; itens novos são acrescentados ao final da sequência.
  - Demais prefixos: HU-nn / CA-nn.m, Q-xx / H-xx, ADR-nnn, Tnn, CT-nn.m, DEF-nnn, Rnn, MUD-nnn.
  - O nome do teste cita o CA (ex.: `deveRejeitarEdicaoAposSubmissao_CA14_2`).
- **Valores numéricos ainda não validados** aparecem marcados como *(sugerido)* ou "proposta".
- **Git:**
  - monorepo `frontend/`, `infra/`, `docs/` e `.github/` (CI);
  - GitHub Flow com branches `tipo/Txx-descricao` de no máximo 2 dias e squash merge;
  - a `main` é protegida desde 29/11/2026: só entra por PR, com os três jobs da CI verdes, sem aprovação obrigatória (o anel de revisão vale por combinação da equipe); `force push` e exclusão são bloqueados, e só o administrador pode pular a regra, também por PR;
  - Conventional Commits em português citando a issue (`feat(apoio): valida limite de palavras (#26)`);
  - PR segue o modelo do Apêndice C do plano, com a seção "Design do incremento".
- **Segredos:** nada de chaves, senhas ou tokens no repositório. As variáveis `VITE_*` do frontend são públicas no bundle.
- **Documentos:** em Markdown, com cabeçalho de título, versão, data, autor, revisor e estado. Uso de IA é sempre declarado (Apêndice D do plano).

## Hierarquia entre os documentos

1. **Fatos confirmados pela equipe** (seção acima) valem sobre tudo.
2. **ERS v2** (`docs/ers/v2/ERS-Grupo8-v2.md`, versão 2.0) é a base de requisitos. O plano mestre **não** está acima dela. Não editar a ERS sem pedido explícito: divergências com o plano, com a implementação ou com os fatos confirmados são levadas ao grupo, não corrigidas por conta própria. A divergência conhecida hoje: o RF15 da ERS cita base externa na similaridade, mas a decisão B2 limita a similaridade a textos internos.
3. **Arquitetura e stack:** vale a implementação (seção "Arquitetura vigente", o diagrama e os READMEs de `infra/` e `frontend/`), não o plano.
4. **Plano mestre** define processo, cronograma, qualidade e riscos. Versão vigente: **plano v1.2** (`docs/plano/v1.2/plano-mestre-v1.2.md`), já enriquecido com a ERS v2. O que mudou em relação à v1.1, e por quê, está em `docs/plano/v1.2/decisoes-plano-v1.2.md`. Não reescrever a arquitetura do plano sem pedido explícito.

## Pontos de atenção

- **Lacunas da implementação em relação à ERS v2:**
  - ainda não existe a similaridade (RF15);
  - o catálogo de orientações é provisório (`previa-0.1`, T89) e não cobre todas as categorias de apoio da ERS;
  - turmas e atividades só têm criação e consulta;
  - o WebSocket no navegador ainda não foi conferido.
- **Teste ponta a ponta na AWS** (`entrelinhas-dev`, 02–03/12/2026):
  - **O que foi feito:** um roteiro pela API, que fica no scratchpad da sessão e não no repositório, com um professor e um estudante sintéticos `@example.com`. A cada correção ou refatoração, deu **23/24**. A única falha é do próprio roteiro: o termo já tinha sido aceito numa rodada anterior.
  - **O que o roteiro cobriu:**
    - login;
    - turma, matrícula e atividade;
    - recusa antes do termo e aceite do termo;
    - etapas e versões;
    - pedido de apoio respondido pelo Bedrock (Mistral) em cerca de 8 s;
    - recusa do pedido de escrita;
    - indicadores e acompanhamento do professor;
    - 401, 403 e 400 nos casos esperados.
  - **Estado dos recursos em 03/12:** NAT **ligado** e RDS **ligado** para a entrega, com `entrelinhas-dev` e `entrelinhas-hml` no ar. Desligar depois da apresentação (07/12), se nenhum ambiente estiver em uso.

  Os detalhes estão no registro de implantação (seções de 02/12 e 03/12).
- **Criação de stack que falha trava o rollback:** o `Deny` do papel de execução (RN04) impede o CloudFormation de apagar o Cognito, e a stack fica em `ROLLBACK_FAILED`. Os buckets e as tabelas ficam para trás (`Retain`). A limpeza está em `docs/operacao/deploy-continuo.md`, seção 5. Na tentativa seguinte, o bucket das redações, que tem nome fixo, precisa já ter sido apagado.
- **Defeitos:**
  - **DEF-002** (issue #137, aberta): a tela de escrita tenta reconectar o WebSocket a cada 15 s, sem fim, com o mesmo access token, que vence em 1 h. Uma aba esquecida gerou cerca de 9 mil chamadas recusadas ao autorizador entre 27 e 29/11. A consulta a cada 10 s também falha em silêncio quando o ID token vence.
  - **DEF-003** (#150) e **DEF-004** (#157): corrigidos nos PRs #151 e #158.
  - O próximo número livre é **DEF-005**.
- **Análise estática** (`1.0.0` × `v2.0.0`, Ruff e radon): a complexidade média das Lambdas caiu de B (9,5) para A (4,2). A pior função hoje é `processador_bedrock.conferir`, D (23), que é a validação da RN01/RN02. Os números estão no relatório (PR #160).
- **Limitações operacionais** (detalhes no `infra/README.md`): S3 e PostgreSQL não formam transação, então pode sobrar registro em `PROCESSANDO`; a DLQ precisa de monitoramento; a notificação por WebSocket pode se repetir ou se perder.
- **Tarefas e issues:**
  - **T01–T65 (issues #5–#66):** foram escritas e estimadas para a arquitetura anterior. Em 30/11/2026, foram fechadas com um comentário que aponta a issue nova que absorve cada uma: T06 (#10) e T10 (#14) como concluídas, e as demais como *not planned*. Só a T05 (#9) continua aberta, à espera do PR #135, que usa "Fecha #9" e não vai fechá-la sozinho.
  - **Backlog vigente:** T66–T124 (issues #72–#130, número da issue = T + 6), vindas de `docs/gestao/backlog-pendente.md` (PR #69), mais T125 (#138), T126 (#139) e T127 (#140). As issues ainda apontam para o arquivo na branch `docs/backlog-pendente`, mantida depois do merge por isso; falta trocar esses links pela `main`. As issues novas foram revisadas em 30/11/2026, e as ressalvas das revisões dos PRs #132, #133 e #134, integrados sem elas, ficaram na #139, na #118, na #120 e na #140.
  - **Commits de 11/11/2026:** entraram direto no `main`, sem PR e sem citar issue.
  - **PRs #1–#3** (backend Spring e base RAG): fechados com comentário em 29/11/2026. **PRs #70 e #71:** fechados sem merge em 30/11/2026, porque o conteúdo deles entrou pelo PR #136.
  - **PRs abertos em 03/12/2026:**
    - **#143, #144 e #146** (Luiz): logs JSON, X-Ray e alarmes; alias e rollback; runbook. Formam uma pilha que depende do #143.
      - O Felipe pediu mudanças no #144 (versão nova ao trocar só um parâmetro; falhas do processador que a métrica `Errors` não vê; `AllAtOnce` sem validação durante a troca) e no #146. O texto do #146 já foi ajustado.
      - O #143 mexe no processador antigo e precisa de rebase.
    - **#135** (Enzo, protótipo T05): com pedido de mudanças.
    - **#160:** rascunho do relatório de Implantação e Entrega, com prints a completar.
  - **PRs #162 e #163** (correções da `entrelinhas-entrega`, 03/12/2026): integrados com a CI verde, mas sem revisor, a pedido de Danilo, por causa do prazo da entrega. A revisão fica para depois.
  - A branch `feat/rf05-rf06-historico-comparacao` (Enzo, componente `HistoricoProcesso`) não tem PR e partiu do #149 antes do merge.
  - **Palavra de fechamento:** "Fecha #n" não fecha issue no GitHub; use `Closes #n` (o modelo de PR ainda usa "Fecha", ver #139).
- O **cronograma é fixo** (B12): 6 semanas, 10 h por pessoa por semana. A v1.2 tem 151 h de tarefas (a v1.1 tinha 144 h) e 5 h de reserva. A área B (frontend) só tem 0,5 h de reserva. Nenhuma área passa de 6,5 h de tarefas por semana. Essas horas foram estimadas para a arquitetura anterior.
- **Prioridades (MoSCoW):**
  - *Must*: RF01–RF10, RF13, RF14, RF16, RF17, RF21, RF22;
  - *Should*: RF11, RF12, RF15, RF18, RF20;
  - *Could*: RF19 (tarefa T64, fora da base).
- **Ordem de corte:** RF19 → RF20 → RF11/RF12 → RF15 → destaque do RF18.
- As etapas (RF17) só aparecem na interface na Semana 4 (M4).
- **Tarefas novas:** T60, T61, T63, T64, T65. **Tarefas removidas:** T38 e T44.
- **Regerar o `.docx` do plano:** usar o conversor do Markdown com Mermaid renderizado pelo mermaid-cli (Chrome local) e atualizar o sumário no Word. Os scripts ficam no scratchpad da sessão, não no repositório.
- Divergências entre ERS v2 e plano v1.1 já decididas a favor da ERS:
  - salvamento automático + versões marcadas por etapa;
  - prazo configurável pelo professor (padrão: aceita e marca atrasada);
  - categorias de apoio dos slides + "pedido de escrita";
  - similaridade automática após a submissão.

  A priorização segue MoSCoW (Alta → Must, Média → Should, Baixa → Could; RF06 é Must). Os RNF partem dos RNF01–13 da ERS, mais RNF14–17 vindos do plano.
- Pendentes: critério do RF09 (B5) e tempo de resposta da IA (B10).
- O piloto com turma fica para depois da entrega. Nas 6 semanas, o plano entrega a demo e o protocolo do piloto.
