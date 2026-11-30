# Relatório DevOps — Assistente de Escrita Processual

| Campo | Valor |
|---|---|
| Versão do documento | 0.2.0 |
| Data | 30/11/2026 |
| Autor | Enzo Machado, com apoio de IA (Codex) |
| Revisor | Pendente, conforme anel A→B→C→D→A |
| Estado | Em revisão; implantação e dashboard com dados reais pendentes |

**Declaração de uso de IA:** Codex auxiliou na leitura do código, proposta de refatoração, workflows, configuração do monitoramento e redação deste relatório. A equipe deve conferir evidências, segurança e implantação antes de aprovar os PRs.

## 1. Repositório e versão inicial

O projeto está em [danilo-sgalvao/PI26-assist-escrita-proc](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc); o responsável informou que a professora já tem acesso. A tag `1.0.0` aponta para `59fbb06`. Ela não corresponde à sequência planejada na Tabela 90 do plano mestre, que reserva `v1.0.0` para a entrega final. A T109 (#115) deve decidir a próxima numeração; nenhuma tag nova será criada antes dessa decisão.

## 2. Leitura de código e dívida técnica

A técnica usada foi **leitura por fluxo de dados** em `POST /v1/producoes`: autenticação e consentimento → registro PostgreSQL → objeto versionado no S3 → SNS/SQS → processador → Bedrock → conferência determinística → DynamoDB e WebSocket. A main atual (commit `4aa9457`, com #136) envia ao modelo o texto numerado e o catálogo, sem identificadores do estudante. A resposta é aceita apenas via `tool use`, e `conferir()` limita códigos e posições antes de montar orientações do catálogo.

A dívida técnica principal continua sendo a falta de compensação entre o `INSERT` no PostgreSQL e o upload no S3. Se o upload falhar, pode restar uma revisão `PROCESSANDO` sem resposta útil ao aluno. O `GET /saude` também é um mock do API Gateway: mede alcance do gateway, não a saúde de Lambdas, PostgreSQL ou Bedrock.

## 3 e 7. Análise estática antes e depois

Foram executados ESLint com Node 22 e Ruff 0.17.6 em três bases: tag inicial `1.0.0` (`59fbb06`), main atual (`4aa9457`) e refatoração proposta (`741ac0c`). O lockfile do frontend é idêntico nas três bases. A configuração padrão do Ruff passou em todas; a seleção adicional `C4,PLR,RET,PERF` expôs os code smells abaixo.

| Verificação | 1.0.0 | Main atual | Refatoração | Interpretação |
|---|---:|---:|---:|---|
| ESLint, erros | 0 | 0 | 0 | Sem regressão no frontend. |
| Ruff configurado, avisos | 0 | 0 | 0 | Gate permanece verde. |
| Ruff adicional, avisos | 4 | 5 | 4 | A refatoração remove o número mágico do limite S3. |

Na main, os cinco avisos adicionais são três `PLR2004` (8192 no autorizador, 3 no processador, 100_000 no processador) e dois `PLR0911` (retornos em ingestão e conferência). Após a refatoração, restam os dois `PLR2004` não relacionados e os dois `PLR0911`. As regras adicionais são diagnóstico, não gate de CI.

## 4 e 6. CI e entrega

A CI existente roda em `pull_request` e em push na `main`: ESLint, Ruff, Bandit, testes, cobertura, build e `sam validate --lint --region us-east-2`. O PR #141 foi reduzido à refatoração e precisa de nova execução verde após a atualização da branch.

A T105 (#111) propõe um `deploy.yml` separado, acionado por tag `vX.Y.Z` integrada à `main` ou manualmente na `main`. Preflight → lint, testes e build → artefato da SPA → OIDC → assets imutáveis → favicon → `index.html` com `no-cache` → invalidação CloudFront. O deploy é serializado e não apaga assets antigos. É **entrega contínua**, pois a publicação depende de tag ou acionamento manual, podendo ainda exigir aprovação do ambiente `production`. A publicação real segue pendente: as stacks foram desligadas em 29/11, conforme a revisão do PR #141, e as variáveis de destino ainda precisam ser configuradas e verificadas.

## 5. Refatoração

O PR #141 aplica **Extract Function** (`ler_texto_s3`) e **Replace Magic Number with Symbolic Constant** (`MAX_BYTES`) no limite de leitura da redação. O teste próprio verifica o valor exato do limite e a rejeição de um byte adicional. A implementação D1 de `analisar`, `conferir`, `tool use` e do texto numerado foi preservada. `Escrita.tsx` permanece sob a T87 (#93), sem alterações neste conjunto de PRs.

Validação local da refatoração: 16 testes Python executados, 15 aprovados e 1 ignorado porque depende de PostgreSQL de teste; Ruff configurado sem avisos. Na main atual, 11 testes frontend passaram, com cobertura de 72,53% de statements e 84,5% de linhas; build concluído.

## 8. Próxima versão

A tag `2.0.0` não será criada. A equipe precisa resolver a divergência entre a tag `1.0.0` existente e a Tabela 90 na T109 (#115), depois definir a próxima tag sobre um commit integrado e validado.

## 9. Observabilidade

A T106 (#112) prepara `probe_success` via Prometheus Blackbox Exporter para `GET /v1/saude` a cada 30 segundos. Essa métrica representa **disponibilidade**, uma Golden Signal; o Grafana provisiona série temporal e média de cinco minutos. `docker compose config -q` e o JSON do dashboard foram validados. Como a stack está desligada e o alvo real não foi configurado, ainda não há série com dados reais nem evidência de `/targets` em `UP`. A métrica cobre o gateway mock e não as dependências internas.
