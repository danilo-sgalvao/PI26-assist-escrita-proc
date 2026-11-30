# Assistente de Escrita Processual — Grupo 8

Trabalho da disciplina **Manutenção de Software** (UFG, 6º semestre). Prova de conceito (POC 2.2) de uma plataforma em que o estudante escreve o próprio texto e uma IA **orienta sem escrever**, enquanto o professor acompanha o processo (versões, interações, evolução).

**Equipe:** Danilo Galvão, Enzo Machado, Felipe Nunes, Luiz Augusto Godinho.
**Idioma:** todo o conteúdo (documentos, código, commits, issues) é em português do Brasil.

## Estrutura do repositório

Monorepo com três pastas principais:
- `frontend/`: SPA em React + TypeScript (nome de produto na interface: "Entrelinhas");
- `infra/`: template AWS SAM, template dos pré-requisitos (rede e PostgreSQL), Lambdas em Python, migração SQL, script de preparo do banco e testes;
- `docs/`: documentos do projeto.

Não existe pasta `backend/`: o backend Java/Spring Boot foi removido do `main` em 11/11/2026. A CI fica em `.github/workflows/ci.yml` (PR #134, 27/11/2026) e roda em todo PR e em push na `main`. São três jobs: o frontend (lint, testes, cobertura e build), o Python (ruff, bandit, testes e cobertura) e a infra (`sam validate --lint`). Ela não usa credenciais nem acessa a conta AWS.

Organização de `docs/`:
- `referencias/`: material externo ou apresentado, somente leitura;
- `ers/`: uma subpasta por versão da ERS;
- `plano/`: uma subpasta por versão do plano;
- `arquitetura/`: design de 19/11/2026 e, em `adr/`, os ADRs;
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
| `docs/manutencao/` | `processo-de-manutencao.md` (PR #132) e os registros `DEF-001-health-check-frontend.md` (corretiva, PR #133) e `MUD-001-reengenharia-serverless.md` (adaptativa, PR #131) | Processo em uso; ajustes do texto na issue #139 |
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
- **Autenticação:** Amazon Cognito com JWT; os usuários são criados pelo administrador. A API REST usa o autorizador Cognito (ID token no cabeçalho `Authorization`), declarado em cada rota no `template.yaml`, e a `GET /saude` fica aberta. Não há autorizador padrão: toda rota nova precisa declarar `Auth: {Authorizer: Cognito}` no evento, senão fica aberta. O WebSocket usa um autorizador Lambda (access token no parâmetro `token`).
- **API:** API Gateway REST (`POST /producoes`, `GET /producoes/{id}`, `GET /saude`) e API Gateway WebSocket (`$connect`, `$disconnect`), ambas no estágio `v1`.
- **Lambdas (Python 3.12, em `infra/lambdas/`):** `ingestao`, `consulta`, `conexao_websocket`, `autorizador` e `processador_bedrock`; `comum.py` concentra a conexão com o PostgreSQL (autenticação IAM e TLS).
- **Dados:**
  - S3 versionado guarda o texto das redações (`redacoes/<id>.txt`);
  - RDS PostgreSQL guarda os metadados (`revisoes`, `conexoes`). O banco é privado. A migração `infra/migrations/001_inicial.sql` é aplicada pelo `infra/scripts/preparar-banco.sh`, num CloudShell em VPC. O script também cria o usuário da aplicação, sem `DELETE` em `revisoes` (RN04);
  - DynamoDB guarda as sugestões, com chave `id_producao`.
- **Fluxo:**
  1. o aluno envia o texto e recebe `202` com `id_producao`;
  2. a ingestão grava a versão no S3 e os metadados no PostgreSQL;
  3. o S3 publica o evento no SNS, que entrega à fila SQS (com DLQ);
  4. o processador consulta o Bedrock e grava as sugestões no DynamoDB;
  5. o aluno é avisado pelo WebSocket e consulta o resultado pela API REST. Sem WebSocket, o frontend consulta a cada 10 segundos.
- **Defesa da RN01/RN02 (prévia da fatia 3, decisão D1, PR #136):** a saída do modelo é fechada em catálogo.
  - **O que vai ao modelo:** o texto do aluno, numerado por parágrafo e frase, e o catálogo de orientações (`infra/lambdas/processador_bedrock/catalogo.json`). Não vai nenhum nome, e-mail ou identificador do aluno.
  - **O que volta:** por *tool use* forçado, de 1 a 3 códigos do catálogo, cada um com o parágrafo e, se for o caso, a frase.
  - **A conferência determinística no código:**
    - recusa a resposta com código fora do catálogo ou posição inexistente;
    - descarta itens em posição incoerente (por exemplo, introdução fora do primeiro parágrafo);
    - descarta o item que trata de uma frase e vem sem ela;
    - transforma resposta fora do formato na orientação de reserva (FA02), sem mostrar o que o modelo escreveu.
  - **O que o aluno lê:** só o texto do catálogo, com a localização e o início do próprio trecho (até 12 palavras).

  A garantia final é essa validação, não o prompt nem o esquema. Sem o *tool use*, o modelo ignorava o prompt (achado no primeiro deploy). Até o PR #136, o modelo recebia só as contagens de palavras, frases e parágrafos e devolvia um entre quatro códigos genéricos.

  Ainda falta, para a fatia 3 completa: o pedido do aluno (D1 prevê texto **e** pedido), a tabela `Interacoes` e o painel de apoio. O catálogo é a versão `previa-0.1`, rascunho que depende da revisão da T89 (ver `docs/arquitetura/modelo-de-dados-e-api.md`, seção 7).
- **Versões:** cada envio gera um identificador e um objeto próprios no S3 versionado. Ainda não há agrupamento das versões de uma mesma produção, e o histórico exibido ao aluno fica só no `sessionStorage` do navegador.
- **Diferenças entre o diagrama e o código:** Route 53 e domínio próprio não estão configurados; a API REST não é um CRUD completo; "Turmas" ainda não existe na migração.
- **Implantação:**
  - fica na região `us-east-2`, a única do projeto AWS;
  - são duas stacks: `entrelinhas-base` (pré-requisitos) e `entrelinhas` (aplicação). A base é criada primeiro e apagada por último;
  - no primeiro deploy, o modelo foi o `amazon.nova-lite-v1:0`, o único modelo de texto da Amazon com chamada direta (*on-demand*) na região;
  - na demonstração de 27/11/2026, a prévia da fatia 3 rodou numa terceira stack, `entrelinhas-f3`, que usa a mesma base. O Nova Lite não teve bom desempenho na orientação por trecho, e Danilo trocou o modelo pelo `mistral.mistral-large-3-675b-instruct` (também com chamada direta na região), que se saiu melhor. A escolha ainda precisa entrar no ADR-006 (issue #73) e passar pela avaliação da T94 (issue #100);
  - o estado e os resultados de cada implantação ficam em `infra/registro-implantacao.md`.

## Propostas do plano mestre (valem até virar ADR ou mudança aprovada)

Continuam valendo as propostas de processo. As de arquitetura e stack do plano v1.2 (Spring Boot, JPA, Flyway, Spring Security com sessão, Spring AI, Docker Compose) foram superadas pela seção acima.

- **Processo:** iterativo, baseado em Scrum, com sprints de 1 semana e quadro Kanban (WIP ≤ 4 em desenvolvimento e ≤ 4 em revisão). Marcos M1–M6, um por semana. Cronograma relativo (Semana 1–6, dias D1–D5), porque D0 ainda não foi definido.
- **Áreas e revisão em anel:** A = Requisitos/Produto/Qualidade (Product Owner), B = Frontend, C = Backend/API/Assistente, D = Persistência/Dados/Infra. Anel de revisão A→B→C→D→A; o autor nunca aprova o próprio trabalho. Ainda falta definir quem fica em cada área (tarefa T01).
- **Similaridade:** contenção de n-gramas de palavras (n = 5), sem veredito de plágio. Ainda não implementada; falta definir onde ela entra na arquitetura vigente.
- **Versões:** o princípio continua sendo a imutabilidade (RN04), com o progresso calculado a partir das versões. O mecanismo do plano (append-only no banco, com UPDATE/DELETE bloqueados) deu lugar ao versionamento do S3.

## Comandos

```powershell
# infra (na raiz do repositório)
python -m unittest discover -s infra/tests -v
sam validate --lint --template-file infra/template.yaml --region <regiao>
sam build --template-file infra/template.yaml --use-container
sam deploy --guided

# frontend (em frontend/)
npm ci
npm run dev
npm test
npm run lint
npm run build
```

Os testes da infra usam dublês dos serviços AWS e não substituem o teste integrado na conta. Sem `boto3` e `psycopg` na máquina, rode-os no container `public.ecr.aws/sam/build-python3.12` (comando no registro de implantação). Se o Node for anterior ao 22.22.2, os testes do frontend nem chegam a iniciar; rode-os no container `node:22`.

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
  - ainda não existem o papel do professor, atividades, etapas (RF17), turmas, acompanhamento e similaridade (RF15);
  - o assistente aponta itens de um catálogo provisório por trecho do texto (prévia da fatia 3), mas ainda não recebe o pedido do aluno, não cobre as categorias de apoio da ERS e não guarda as interações;
  - falta agrupar as versões de uma mesma produção e ler o histórico pelo servidor.
- **Teste ponta a ponta na AWS parcial:**
  - **O que funcionou** (demonstração de 27/11/2026): as Lambdas rodaram contra o banco real, e a cadeia S3 → SNS → SQS → Bedrock → DynamoDB processou 17 redações sintéticas, sem falha e com as DLQs vazias.
  - **O que falta confirmar:** a chegada do aviso pelo WebSocket no navegador e a recusa do `GET` para outro aluno.
  - **Estado dos recursos:** desligados desde 29/11 (NAT removido e RDS parado; o RDS religa sozinho por volta de 06/12/2026). As stacks `entrelinhas-base`, `entrelinhas` e `entrelinhas-f3` foram mantidas.

  Os detalhes estão no registro de implantação.
- **Defeito conhecido, DEF-002 (issue #137, aberta em 30/11/2026):** a tela de escrita (`frontend/src/pages/Escrita.tsx`) tenta reconectar o WebSocket a cada 15 s, sem fim, com o mesmo access token, que vence em 1 h. Uma aba esquecida aberta gerou cerca de 9 mil chamadas recusadas ao autorizador entre 27 e 29/11. Pela leitura do código, a consulta a cada 10 s também falha em silêncio quando o ID token vence. O próximo número livre é DEF-003.
- **Limitações operacionais** (detalhes no `infra/README.md`): S3 e PostgreSQL não formam transação, então pode sobrar registro em `PROCESSANDO`; a DLQ precisa de monitoramento; a notificação por WebSocket pode se repetir ou se perder.
- **Tarefas e issues:**
  - **T01–T65 (issues #5–#66):** foram escritas e estimadas para a arquitetura anterior. Em 30/11/2026, foram fechadas com um comentário que aponta a issue nova que absorve cada uma: T06 (#10) e T10 (#14) como concluídas, e as demais como *not planned*. Só a T05 (#9) continua aberta, à espera do PR #135, que usa "Fecha #9" e não vai fechá-la sozinho.
  - **Backlog vigente:** T66–T124 (issues #72–#130, número da issue = T + 6), vindas de `docs/gestao/backlog-pendente.md` (PR #69), mais T125 (#138), T126 (#139) e T127 (#140). As issues ainda apontam para o arquivo na branch `docs/backlog-pendente`, mantida depois do merge por isso; falta trocar esses links pela `main`. As issues novas foram revisadas em 30/11/2026, e as ressalvas das revisões dos PRs #132, #133 e #134, integrados sem elas, ficaram na #139, na #118, na #120 e na #140.
  - **Commits de 11/11/2026:** entraram direto no `main`, sem PR e sem citar issue.
  - **PRs #1–#3** (backend Spring e base RAG): fechados com comentário em 29/11/2026. **PRs #70 e #71:** fechados sem merge em 30/11/2026, porque o conteúdo deles entrou pelo PR #136.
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
