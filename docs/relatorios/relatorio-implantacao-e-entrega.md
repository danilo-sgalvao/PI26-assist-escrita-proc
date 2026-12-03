# Relatório do projeto final — Implantação e Entrega de Software

| Campo | Valor |
|---|---|
| Versão | 0.1 (rascunho) |
| Data | 02/12/2026 |
| Projeto | Entrelinhas — Assistente de Escrita Processual (POC 2.2), Grupo 8 |
| Equipe | Danilo Galvão, Enzo Machado, Felipe Nunes, Luiz Augusto Godinho |
| Repositório | https://github.com/danilo-sgalvao/PI26-assist-escrita-proc (público) |
| Versões | `1.0.0` (27/11/2026, `59fbb06`) → `v2.0.0` (02/12/2026, `11020b0`) |
| Estado | Rascunho para a equipe completar os prints marcados com **[Print]** |

## Resumo

O projeto é uma aplicação serverless na AWS:
- **Frontend:** SPA em React e TypeScript, publicada no S3 com CloudFront.
- **API:** API Gateway REST e WebSocket, com Cognito.
- **Backend:** Lambdas em Python 3.12.
- **Dados:** PostgreSQL (RDS), S3 versionado e DynamoDB.
- **Assistente:** Amazon Bedrock, com saída fechada num catálogo de orientações.

Entre a `1.0.0` e a `v2.0.0`, foram 20 commits na `main`, todos por PR com a CI verde, e 82 arquivos alterados (+6.539 −165). Nesse período:
- o sistema passou do envio isolado de um texto para o **processo de escrita completo**: turmas, atividades, etapas, versões, pedido de apoio e acompanhamento do professor;
- ganhou **deploy contínuo por tag**, **refatorações medidas** e **monitoramento com Prometheus e Grafana**.

| Item do enunciado | Onde está | Seção |
|---|---|---|
| 1. GitHub e tag 1.0.0 | Repositório público; tag `1.0.0` | 1 |
| 2. Leitura de código e dívida técnica | `infra/lambdas/` | 2 |
| 3. Análise estática inicial | Ruff, radon e ESLint na `1.0.0` | 3 |
| 4. Pipeline de CI/CD | `.github/workflows/ci.yml` e `deploy.yml` | 4 |
| 5. Refatorações em PRs | #141, #159, #153 e o commit `7b40d04` do #149 | 5 |
| 6. CI a cada PR | 61 execuções da CI | 6 |
| 7. Análise estática final | `1.0.0` × `v2.0.0` | 7 |
| 8. Nova tag | `v2.0.0` | 8 |
| 9. Métrica pelos Golden Signals com Prometheus e Grafana | `monitoring/` | 9 |

## 1. Repositório e versão inicial

- O repositório é **público**, então a professora tem acesso de leitura sem convite.
- **Tag `1.0.0`:** criada em 27/11/2026 no merge do PR #134 (`59fbb06`), que introduziu a CI. Ela marca a primeira versão implantada, a da demonstração de 27/11.
- **Proteção da `main`** (desde 29/11/2026): só entra por PR, com os três jobs da CI verdes; *force push* e exclusão são bloqueados.

**[Print]** Página *Tags* do GitHub com `1.0.0` e `v2.0.0`.

## 2. Leitura de código e dívida técnica

**Técnica: leitura por fluxo de dados** (*data flow reading*). O caminho seguido foi o de `POST /v1/producoes` na versão `1.0.0`, o único fluxo completo dessa versão, nesta ordem:
1. validação do token e do corpo;
2. `INSERT` em `revisoes` (PostgreSQL);
3. `put_object` no S3;
4. evento S3 → SNS → SQS;
5. leitura da versão exata pelo processador;
6. Bedrock;
7. DynamoDB e atualização do estado;
8. aviso pelo WebSocket.

Arquivos: `infra/lambdas/ingestao/app.py`, `processador_bedrock/app.py` e os testes.

**Dívida técnica identificada:**

| # | Dívida | Situação na `v2.0.0` |
|---|---|---|
| D1 | O `INSERT` é confirmado antes do `put_object`. Se o upload falha, a API devolve 503, mas a linha fica em `PROCESSANDO` (não há transação entre S3 e PostgreSQL) | Documentada em `docs/dados/arquitetura-de-dados.md`, seção 3. No fluxo novo, o pedido sem resposta vira `INDISPONIVEL` depois de 30 minutos. A reconciliação automática fica na T107 |
| D2 | `GET /saude` é um *mock* do API Gateway e não mede o backend | Mantida. A sonda do Prometheus passou a conferir também uma rota protegida (seção 9) |
| D3 | O teste de integração dependia de um PostgreSQL externo e ficava ignorado localmente | Resolvida: a CI sobe um PostgreSQL 16 e roda os testes integrados (#149) |
| D4 | O bloco de leitura limitada do S3 aparecia copiado, com números mágicos | Resolvida pelo #141 (seção 5) |

A leitura de código continuou nas revisões dos PRs e achou defeitos que a CI não pegava (seção 5.4).

## 3. Análise estática inicial (`1.0.0`)

| Ferramenta | Configuração | Resultado na `1.0.0` |
|---|---|---|
| ESLint (frontend) | `frontend/eslint.config.js` | 1 erro (variável sem uso num teste) |
| Ruff 0.17.6 (Python) | `infra/ruff.toml` (regras padrão do projeto) | 0 |
| Ruff, regras extras de *code smell* | `--select C4,PLR,RET,PERF` | 4: 3× `PLR2004` (número mágico), 1× `PLR0911` (muitos `return`) |
| radon 6.0.1, complexidade ciclomática | `infra/lambdas` | Média **B (9,5)**; pior função **C (15)**; 5 funções com nota C |
| radon, índice de manutenibilidade | `infra/lambdas` | Pior arquivo: `processador_bedrock/app.py`, A (38,0) |

O código Python das Lambdas tinha 264 linhas.

## 4. Pipeline de CI/CD

### 4.1 Integração contínua (`.github/workflows/ci.yml`)

Roda **em todo PR e em todo push na `main`**. São três jobs em paralelo, sem credenciais da AWS:

| Job | Sequência | Por quê |
|---|---|---|
| Frontend | `npm ci` → `npm run lint` → testes com cobertura → `npm run build` | Lint primeiro, porque falha rápido e é barato. O build por último, para garantir que o que passou nos testes compila |
| Python | instalação → PostgreSQL 16 temporário com as migrações e as permissões reais → Ruff → Bandit → testes com cobertura | As permissões de banco (RN04) e as migrações são testadas contra um PostgreSQL de verdade. Bandit faz a análise de segurança |
| Infra | `sam validate --lint` | O template é validado antes de qualquer deploy |

A `main` só aceita PR com os três jobs verdes.

### 4.2 Entrega contínua (`.github/workflows/deploy.yml`, #145)

Uma tag `vX.Y.Z` na `main`, ou o disparo manual com uma tag existente, roda:
1. **Conferir a tag:** o padrão está certo e o commit está na `main`.
2. **Aprovação:** o ambiente `hml` do GitHub tem **revisor obrigatório** e só aceita tags `v*`.
3. **Testes do commit implantado.**
4. **Credenciais por OIDC.** Não há chave da AWS guardada no GitHub: o papel só pode ser assumido por jobs do ambiente `hml` deste repositório (`infra/entrega-github.yaml`).
5. **Backend:** `implantar.sh hml` faz `sam build`, gera um change set e **recusa executá-lo se algum recurso com dados for substituído ou removido**: bucket, tabela, Cognito, banco, fila ou grupo de log (`conferir_change_set.py`). Só depois disso ele executa.
6. **Site:** `publicar-site.sh` gera a SPA com as saídas da stack. Ele publica os *assets* com cache imutável, o `index.html` por último e sem cache, e invalida o CloudFront.
7. ***Smoke test*** (`teste_fumaca.py`):
   - `/saude` responde;
   - sem token, a API recusa;
   - um envio é processado;
   - outro aluno recebe 404;
   - chegam de 1 a 3 orientações.

### 4.3 Por que entrega contínua e não implantação contínua

Cada commit é **integrado e verificado** automaticamente, e a `main` fica sempre pronta para implantar. A **implantação em si exige uma decisão humana**: a tag e a aprovação do ambiente. Os motivos:

- **Dados que não podem se perder (RN04):** o histórico de versões é imutável. Um deploy automático a cada push poderia substituir um recurso com dados. O change set conferido e a aprovação humana são duas barreiras.
- **Migrações manuais:** o banco é privado na VPC, e as migrações rodam pelo CloudShell (`preparar-banco.sh`) antes do deploy que depende delas.
- **Custo e infraestrutura que liga e desliga:** o NAT e o RDS ficam desligados fora das sessões. Um deploy automático com eles desligados falharia no *smoke test*.

### 4.4 Ambientes

São dois ambientes com stacks próprias (#142 e #152), `entrelinhas-dev` e `entrelinhas-hml`. Cada um tem o próprio banco (`entrelinhas_dev` e `entrelinhas_hml`) na mesma instância RDS, sem custo extra. O `dev` é implantado à mão com o `implantar.sh`. O `hml` é implantado pela pipeline.

**Evidências:**
- Deploy da `entrelinhas-dev` em 02/12/2026: `Change set conferido: 65 mudança(s), nenhuma em recurso de dados com risco`.
- Teste de ponta a ponta pela API na `dev`: **23/24 verificações** OK. A única falha é do roteiro de teste, porque o termo já tinha sido aceito numa rodada anterior. O teste cobre:
  - login;
  - turma, matrícula e atividade;
  - termo, etapas e versões;
  - pedido de apoio respondido pelo Bedrock em 8 s;
  - recusa do pedido de escrita;
  - acompanhamento do professor;
  - recusas de permissão (401 e 403).
- Execução do deploy da `v2.0.0`: https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/actions/runs/47013723128

**[Print]** Execução do deploy da `v2.0.0` no GitHub Actions, com os passos verdes e a aprovação do ambiente `hml`.
**[Print]** Site no ar (CloudFront): tela do estudante com uma orientação do assistente.

## 5. Refatorações

Cada refatoração entrou num PR que nomeia a técnica, com os testes existentes como proteção.

### 5.1 PR #141 — *Extract Function* e *Replace Magic Number with Symbolic Constant*

A leitura limitada de um objeto do S3 (`read(100_001)`, comparação com `100_000` e erro) aparecia **três vezes** no `processador_bedrock/app.py`. As três passaram a usar `ler_texto_s3(objeto, descricao)`, e o limite virou a constante `MAX_BYTES`. Resultado: 3 cópias viraram 1 função, e 6 literais viraram 1 constante.

### 5.2 PR #159 — *Replace Conditional with Dispatch Table* e *Extract Function*

O `escrita.py`, que entrou no #149, roteava as 24 rotas por uma cadeia de `if path == …` dentro de duas funções. Cada rota virou uma função registrada num dicionário `(método, recurso) → função` pelos decoradores `@rota` e `@rota_producao`. A lógica repetida também foi extraída: dono da turma, prazo e comparação.

| `infra/lambdas/escrita.py` | Antes | Depois |
|---|---|---|
| Pior função (radon) | `executar_producao` **F (49)** | `salvar` B (10) |
| `executar` | **E (39)** | B (7) |
| Complexidade média | B (7,4) | **A (3,1)** |
| Índice de manutenibilidade | C (3,3) | B (11,0) |
| Ruff, regras extras | 9 | 0 |

Um teste novo garante que a tabela e o `template.yaml` têm as mesmas rotas. A `dev` foi reimplantada com a refatoração, e o teste de ponta a ponta deu o mesmo resultado (23/24).

### 5.3 Commit `7b40d04` (PR #149) — *Extract Component*

O `Escrita.tsx` foi dividido em `Editor`, `HistoricoVersoes` e `PainelRevisao`, antes de o fluxo novo ser construído, com os testes da tela como proteção (`docs/manutencao/refatoracao-editor-T87.md`).

### 5.4 PR #153 — refatorações de banco (Ambler e Sadalage)

- ***Add Lookup Table*:** as etapas viraram a tabela `etapas`. Seis colunas passaram a referenciá-la.
- ***Add Foreign Key Constraint*:** as transições e os pedidos de apoio passaram a referenciar a versão que citam.

A migração `003` confere os dados existentes antes das restrições e tem reversão (`docs/dados/migracoes-e-rollback.md`).

### 5.5 Defeitos encontrados na revisão

| Registro | Defeito | Como foi achado |
|---|---|---|
| DEF-003 (#150, PR #151) | 23 rotas sem autorizador Cognito; o WebSocket sem permissão no banco; falhas sem log | Leitura do PR #149 e reprodução num PostgreSQL 16 |
| DEF-004 (#157, PR #158) | A consulta de apoios respondia 503 porque o DynamoDB devolve `Decimal` | Teste de ponta a ponta na AWS. O log do DEF-003 mostrou o `TypeError` |

Os dois têm teste de regressão que falha no código antigo.

## 6. CI a cada PR

Desde a `1.0.0`, a CI rodou **61 vezes**. Cada um dos 20 PRs integrados teve os três jobs verdes antes do merge. Houve **1 falha**, no PR do alias e do rollback (`feat/T109-release-rollback`, execução 46530261004), corrigida no próprio PR antes de qualquer merge. As execuções "canceladas" na `main` são esperadas: com merges em sequência, a CI cancela a execução anterior da mesma branch.

**[Print]** Aba *Checks* de um PR (por exemplo, o #159) com os três jobs verdes.
**[Print]** Lista de execuções da CI em *Actions*.

## 7. Análise estática final (`1.0.0` × `v2.0.0`)

| Medida | `1.0.0` | `v2.0.0` | Leitura |
|---|---|---|---|
| Linhas de Python nas Lambdas | 264 | 1.120 | O sistema ficou 4 vezes maior (fluxo completo) |
| ESLint, erros | 1 | 0 | Corrigido |
| Ruff, regras do projeto | 0 | 0 | Mantido |
| Ruff, regras extras, só nas Lambdas | 4 | 7 | Cresceu menos que o código |
| Complexidade média (radon) | B (9,5) | **A (4,2)** | Caiu à metade, com 4 vezes mais código |
| Pior função | C (15) | D (23), `conferir` | A conferência determinística da RN01/RN02 (ver abaixo) |
| Funções com nota C ou pior | 5 | 7 | Em 4 vezes mais código |
| Pior índice de manutenibilidade | A (38,0) | B (11,0), `escrita.py` | Era C (3,3) antes do #159 |

**Evolução no meio do caminho.** Antes do #159, a `main` chegou a ter `executar_producao` **F (49)**, `executar` **E (39)** e 26 avisos das regras extras. O PR #159 eliminou as duas piores funções.

**Dívida que fica:** `conferir` D (23), no `processador_bedrock/app.py`, é a validação determinística da resposta do modelo, a garantia da RN01/RN02. A complexidade dela é proporcional às regras de negócio. A próxima refatoração seria separar cada regra numa função de validação.

## 8. Nova versão

A tag **`v2.0.0`** foi criada em 02/12/2026 em `11020b0`, depois da CI verde na `main` e do deploy validado na `dev`. Ela usa o prefixo `v`, porque é o padrão que a pipeline de entrega aceita (`v*`). A `1.0.0` é anterior à pipeline.

## 9. Observabilidade: Prometheus e Grafana

**Métricas e justificativa (Golden Signals do Google SRE).**

| Sinal | Métrica | Justificativa |
|---|---|---|
| **Erros** (disponibilidade) | `probe_success{job="api_saude"}`, média em 5 min | Se a entrada da API cai, o estudante não salva o texto |
| **Latência** | `probe_duration_seconds` e `probe_http_duration_seconds` por fase | O salvamento automático a cada minuto e o pedido de apoio dependem do tempo de resposta |
| **Erros** (segurança) | `probe_success{job="api_protegida"}`: `GET /eu` sem token precisa receber 401 | Confere continuamente o autorizador Cognito, o que teria detectado o DEF-003 |

O tráfego e a saturação ficaram de fora. Na POC, o tráfego é quase zero, e a saturação das Lambdas e do API Gateway é gerenciada pela AWS.

**Implementação (`monitoring/`, #155):**
- o *blackbox exporter* sonda a API a cada 30 s;
- o Prometheus coleta;
- o Grafana tem a fonte de dados e o painel provisionados.

Os alvos saem da saída `UrlRest` da stack (`configurar-alvos.sh`), e tudo roda com `docker compose`, com as portas só em `127.0.0.1`.

**[Print]** Prometheus em `/targets` com os dois alvos `UP`.
**[Print]** Painel "Assistente de Escrita: disponibilidade e latência da API" com dados reais.

## 10. Entrega integrada com as outras disciplinas

- **Persistência de Dados:**
  - `docs/dados/arquitetura-de-dados.md`;
  - `docs/arquitetura/adr/ADR-011-persistencia-poliglota.md`;
  - `docs/dados/modelo-er-e-dicionario.md`;
  - `docs/dados/migracoes-e-rollback.md`;
  - migrações `001` a `003` com testes;
  - um banco por ambiente.
- **Manutenção de Software:**
  - `docs/manutencao/processo-de-manutencao.md`;
  - registros DEF-001 a DEF-004 e MUD-001;
  - ADR-010.

## 11. Uso de IA

Parte do código, dos testes, das revisões e deste rascunho foi feita com apoio de IA: Claude Code (Claude Opus 5.5) e Codex. Cada PR declara o uso. A equipe revisou e decidiu o que entrou.
