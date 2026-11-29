# Relatório DevOps — Assistente de Escrita Processual

Data: 29/11/2026. Estado: branch e tag inicial publicadas; CI do push aprovada; PR, deploy, tag final e dashboard com dados reais pendentes.

## 1. GitHub e versão inicial

O remoto já existe: [danilo-sgalvao/PI26-assist-escrita-proc](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc). A branch local de partida foi `docs/T05-T06-regularizacao`; a versão remota atual da `main` já continha uma CI de testes e cobertura. Não foi possível verificar convite da professora sem o identificador dela ou acesso às permissões do repositório. A tag inicial [`1.0.0`](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/releases/tag/1.0.0) foi publicada sobre o commit `59fbb06` da `main`, antes da refatoração. A tag final deve apontar para o merge aprovado da evolução.

**Evidência pendente:** convite da professora aceito ou permissão em *Settings > Collaborators*.

## 2. Leitura de código e dívida técnica

Aplicou-se **leitura por fluxo de dados** em `POST /v1/producoes`: validação do token e do corpo → `INSERT` em PostgreSQL → upload S3 → evento SNS/SQS → leitura da versão exata → Bedrock → DynamoDB e atualização do estado → WebSocket. O caminho foi conferido em `infra/lambdas/ingestao/app.py`, `processador_bedrock/app.py` e nos testes.

Dívida principal: o `INSERT` é confirmado antes do `put_object`. Se o upload falhar, a API devolve 503, mas a revisão pode permanecer em `PROCESSANDO`. Falta reconciliação ou compensação durável. O teste `test_ingestao_nao_confirma_se_s3_falhar` cobre a resposta, mas não verifica remoção do registro. Outra dívida: o endpoint `/saude` é mock do API Gateway, portanto não mede as dependências do backend. Há ainda um teste de integração que depende de PostgreSQL externo e fica ignorado no ambiente local.

## 3 e 7. Análise estática antes e depois

Ferramentas: ESLint do frontend e Ruff 0.17.6 no Python. Linha de base: `origin/main` atualizada (commit `59fbb06`); reanálise: branch da refatoração. Usou-se a configuração `infra/ruff.toml` nas duas execuções.

| Ferramenta | Antes | Depois | Evolução |
|---|---:|---:|---|
| ESLint, erros | 1 | 0 | Variável não usada no teste de WebSocket corrigida. |
| Ruff, avisos configurados | 0 | 0 | O gate já estava verde na `main`; manteve-se verde. |

A linha de base do Ruff veio de `git archive origin/main infra`; as duas execuções usaram Ruff 0.17.6. O arquivo `infra/ruff.toml` ignora capturas amplas nos handlers. O risco transacional identificado pela leitura manual continua aberto, embora o gate Ruff esteja verde.

## 4 e 6. Pipeline e método de entrega

Arquivo: `.github/workflows/ci.yml`, já presente na `main` e estendido nesta entrega. Eventos `push` em qualquer branch e `pull_request`. Os jobs existentes executam Ruff, Bandit, testes e cobertura Python, lint, testes e cobertura frontend, build, além de `sam validate --lint`. O build agora publica um artefato da SPA. O deploy só roda após o job de qualidade, em push para `main`: credenciais temporárias via OIDC → sincronização de `frontend/dist` para o bucket da stack → invalidação do CloudFront.

A estratégia é **entrega contínua**: cada commit/PR é validado, mas só o código integrado na `main` é publicado. Isso evita publicar código de PR sem revisão. O pipeline publica a SPA; o backend SAM e sua migração dependem de parâmetros e recursos externos descritos em `infra/README.md`, e não são provisionados por esta rotina.

Para ativar o deploy, defina as variáveis do repositório `AWS_REGION` (a Região selecionada em AWS Settings), `AWS_ROLE_ARN`, `FRONTEND_BUCKET`, `CLOUDFRONT_DISTRIBUTION_ID`, `VITE_API_URL`, `VITE_WEBSOCKET_URL` e `VITE_COGNITO_CLIENT_ID`. Configure o papel OIDC com confiança restrita à branch `main` e permissões mínimas para o bucket e a invalidação. Confirme a Região em **AWS Settings > View all projects > Overview > Additional Info > Region** e o plano em AWS Settings antes do deploy. A execução de push [#4](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/actions/runs/46267250457) terminou com sucesso: frontend, Python e validação SAM verdes; entrega ignorada por ser branch de trabalho. Ainda falta a execução de evento `pull_request` e o deploy da `main`.

## 5. Refatoração

Técnica aplicada: **Extract Function**. A contagem de palavras, frases e parágrafos foi extraída de `analisar` para `extrair_metricas` em `processador_bedrock/app.py`; o teste garante os três valores. A mudança torna explícito que apenas contagens são enviadas ao Bedrock e deixa a transformação pura testável separadamente. A correção de ESLint remove a variável não usada. A `main` já havia corrigido a ordenação de imports do Python. No PR, usar título `refactor(processador): Extract Function das métricas` e anexar este relatório, diff e resultados de CI. O branch `refactor/devops-observabilidade` foi publicado. A criação do PR pelo conector GitHub retornou HTTP 403, `Resource not accessible by integration`; o formulário direto está em https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/pull/new/refactor/devops-observabilidade .

## 8. Versão final

Criar `2.0.0` no commit da `main` após merge, CI verde e deploy validado. Registrar SHA, URL da tag e URL de execução da pipeline. Não se deve antecipar a tag em uma branch local ou em uma implantação não confirmada.

## 9. Observabilidade

Métrica: `probe_success` do blackbox exporter, medida a cada 30 segundos em `GET /v1/saude`. Ela representa **disponibilidade**, uma das Golden Signals do Google. Prometheus coleta; Grafana provisiona um dashboard com percentual médio nos últimos cinco minutos e histórico 0/1. Arquivos em `monitoring/`. Validação realizada: `docker compose config -q`; ainda faltam URL real da stack e execução persistente para produzir série temporal e captura do dashboard. O probe só comprova alcance do gateway mock.

## Verificações locais

| Verificação | Resultado |
|---|---|
| Python `unittest` | 10 testes executados: 9 passaram, 1 ignorado por falta de PostgreSQL de teste. |
| Frontend Vitest com Node 22.22.2 | 3 arquivos, 7 testes passaram. |
| TypeScript + Vite build | Passou; artefato gerado em diretório temporário. |
| ESLint | 0 erros após correção. |
| Ruff configurado | 0 avisos na branch atual. |
| Docker Compose | Configuração válida. |

## Evidências remotas pendentes

1. Acesso da professora: convite aceito ou permissão no GitHub.
2. PR da refatoração e execução verde de *Actions* no evento `pull_request`.
3. Execução verde do deploy na `main` e URL pública da aplicação.
4. Tag `2.0.0` no commit integrado, com SHA.
5. Captura de `/targets` em `UP` e dashboard Grafana com dados reais.
