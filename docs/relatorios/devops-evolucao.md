# Relatório final — Implantação e Entrega de Software

Versão para conferência do grupo · 07/12/2026 · Redação: Codex com base no código e nos registros da equipe · Revisão do Grupo 8: pendente. Projeto: **Assistente de Escrita Processual — Grupo 8**. Este relatório usa o histórico Git disponível localmente até `origin/main` em `c5ce0b6` e os registros versionados da equipe. Links do GitHub podem exigir acesso ao repositório. As evidências confirmadas e as pendências remanescentes são identificadas nas seções correspondentes.

Repositório: [danilo-sgalvao/PI26-assist-escrita-proc](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc).

## 1. GitHub e versão inicial

A tag anotada [`1.0.0`](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/releases/tag/1.0.0) aponta para o commit `59fbb06` de 27/11/2026. Ela marca a versão anterior às refatorações e ao deploy por tag. **Acesso da professora:** confirmado pelo grupo em 07/12/2026. Para o PDF, anexar uma captura de *Settings > Collaborators* se a avaliação exigir prova visual; o histórico Git não revela permissões do repositório.

## 2. Leitura de código e dívida técnica

Técnica: **leitura por fluxo de dados**, do `POST /v1/producoes` à resposta do processamento. O fluxo passa por autenticação e validação em `infra/lambdas/ingestao/app.py`, gravação em PostgreSQL, upload em S3, enfileiramento por SNS/SQS, leitura e análise em `infra/lambdas/processador_bedrock/app.py`, atualização de estado e aviso por WebSocket. O código e os testes da tag `1.0.0` servem de linha de base.

Dívida identificada: PostgreSQL e S3 não compartilham transação. Se o `INSERT` for confirmado e o `put_object` falhar, a API responde 503, mas pode restar uma produção em `PROCESSANDO`. O teste da falha de S3 cobre a resposta; falta uma compensação ou reconciliação durável. O [registro de implantação](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/blob/main/infra/registro-implantacao.md) e o `infra/README.md` também reconhecem essa limitação. Ela permanece aberta em `v2.0.0`.

## 3 e 7. Análise estática antes e depois

As tags foram extraídas para diretórios separados, sem alterar o código. Reproduzi a análise em 07/12/2026 com Ruff **0.17.6** e radon **6.0.1**. Os JSONs por tag e o procedimento de coleta estão em [`evidencias/`](evidencias/README.md). O comando do gate da CI foi `ruff check infra --output-format json`; para procurar code smells além do gate, executei `ruff check infra --select C4,PLR,RET,PERF --output-format json`. O radon recebeu `radon cc -s -j infra/lambdas` e `radon raw -j infra/lambdas`. As saídas guardam o prefixo temporário `/tmp/assist-static/antes` ou `/tmp/assist-static/depois` nos caminhos, que identifica o snapshot analisado.

| Medida nas Lambdas | `1.0.0` (`59fbb06`) | `v2.0.0` (`11020b0`) | Leitura |
|---|---:|---:|---|
| Linhas de código fonte (radon SLOC) | 227 | 895 | O escopo cresceu com novas rotas e funções. |
| Complexidade média das funções de topo | 9,5 (B) | 4,24 (A) | Funções menores reduziram a média; a comparação inclui código novo. |
| Maior complexidade de função de topo | 15 (C) | 23 (D) | A pior função agora é `processador_bedrock.conferir`. |
| Avisos Ruff no gate configurado | 0 | 0 | O gate permaneceu verde. |
| Avisos Ruff extras (`C4,PLR,RET,PERF`) | 4 | 17 | Cresceram com o código; não se deve afirmar melhora global de lint. |

Na versão final, as regras extras encontraram 12 `PLR2004` (valores mágicos), 2 `PLR0911` (muitos retornos), 1 `PLR0913`, 1 `PLR0917` e 1 `RET504`. Esses são candidatos a dívida técnica, sujeitos a revisão caso a caso. A refatoração pontual do [PR #159](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/pull/159) traz uma comparação de mesmo módulo antes/depois: em `escrita.py`, a complexidade média caiu de 7,4 para 3,1, o índice de manutenibilidade subiu de 3,3 para 11,0, e os avisos das quatro famílias caíram de 9 para 0. A comparação entre tags mede o produto inteiro e tem escopo diferente da comparação do PR.

O Ruff configurado ignora algumas regras por arquivo em `infra/ruff.toml`. O risco de inconsistência entre PostgreSQL e S3 identificado na leitura manual continua aberto, embora o gate esteja verde.

## 4 e 6. Pipeline e método de entrega

A [CI integrada na main](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/blob/main/.github/workflows/ci.yml) executa nos eventos `pull_request` e `push` para `main`. A branch deste relatório amplia `push.branches` para `**`, cobrindo pushes em qualquer branch. Há três jobs independentes: (1) frontend: `npm ci`, ESLint, testes com cobertura e build; (2) Python: PostgreSQL temporário, migrações, Ruff, Bandit, testes com cobertura e artefato; (3) infraestrutura: `sam validate --lint`. A ordem dentro de cada job instala dependências, valida código e comportamento, e só então produz o artefato ou relatório. Os jobs paralelos reduzem o tempo de resposta do PR. A proteção da `main` exige os três jobs verdes, conforme `CLAUDE.md`.

O [workflow de deploy](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/blob/main/.github/workflows/deploy.yml) é disparado por tag `v*` ou manualmente. Ele confere se a tag está na `main`, espera a aprovação do ambiente `hml`, testa o commit, obtém credenciais temporárias por OIDC, implanta o backend com SAM, publica o frontend no S3/CloudFront e executa um smoke test. A escolha é **entrega contínua com promoção controlada**: cada PR valida uma versão candidata, e uma tag aprovada inicia a implantação em homologação. As migrações de banco precisam ser aplicadas antes pelo procedimento documentado em `docs/operacao/deploy-continuo.md`.

**Conferência do item 4 do enunciado:** a redação exige que a pipeline rode a cada commit e inclua testes e subida da aplicação. A CI desta branch cobre os pushes de todas as branches, mas só faz testes, análise e build; o deploy de `hml` ocorre por tag ou acionamento manual. Assim, pela leitura literal, a parte da subida a cada commit permanece **parcial**. Pergunta para a professora: *“A entrega contínua com testes em cada commit e implantação de homologação somente após tag aprovada atende ao item 4, ou a aplicação deve ser implantada automaticamente em um ambiente a cada commit?”* Se a resposta exigir implantação por commit, o grupo precisará acrescentar um deploy automático em `dev` após os testes, preservando a promoção controlada para `hml`.

O [registro de 03/12/2026](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/blob/main/infra/registro-implantacao.md) relata três tentativas do deploy de `v2.0.0`: duas falhas de permissão corrigidas nos PRs #162 e #163, depois `CREATE_COMPLETE` com 65 recursos e **7/7 verificações** no smoke test. O GitHub confirma a [CI verde do commit da tag](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/actions/runs/47012787892) e a [execução de deploy concluída com sucesso](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/actions/runs/47013723128). A [branch deste relatório](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/tree/ci/execucao-todas-branches) fecha a lacuna literal do requisito “a cada commit”: também valida pushes em branches sem PR aberto. A [execução #70 da CI](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/actions/runs/47934022127) foi concluída com sucesso nesse evento, antes da abertura do PR; os três jobs passaram. Ver [registro da execução](evidencia-ci-push-2026-12-07.md).

## 5. Refatorações em Pull Requests

| Técnica | Mudança e proteção | Evidência |
|---|---|---|
| **Extract Component** | `Escrita.tsx` foi separado em `Editor`, `PainelRevisao` e `HistoricoVersoes`, mantendo testes de envio e revisão. O módulo original caiu de 12.667 para 9.281 bytes (26,7%). | [Registro T87](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/blob/main/docs/manutencao/refatoracao-editor-T87.md) e commit `7b40d04` (integrado à evolução da escrita) |
| **Extract Function** | A leitura limitada do texto no S3 foi extraída do processador, preservando o limite de tamanho e os testes. | Commit `8317173` na `main` |
| **Replace Conditional with Dispatch Table** e **Extract Function** | As 24 rotas de `escrita.py` passaram a uma tabela de despacho; um teste compara as rotas com `template.yaml`. A função de complexidade F (49) deixou de existir. | [PR #159](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/pull/159), commit `11020b0` |

Os PRs são a evidência de revisão e execução da CI no evento `pull_request`. Para o [PR #159](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/pull/159), a [CI do PR terminou com sucesso](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/actions/runs/47012366849). Anexar capturas dos checks de cada PR ao PDF final facilita a avaliação.

## 8. Versão final

A tag anotada [`v2.0.0`](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/releases/tag/v2.0.0) aponta para `11020b0` de 02/12/2026, descendente de `1.0.0` e ancestral da `main` observada. O nome usa prefixo `v`, ao contrário da primeira tag; ambas identificam os marcos exigidos. O deploy em `hml` foi registrado no dia seguinte. As correções #162 e #163 são posteriores à tag e alteram o papel de entrega, não o commit implantado.

## 9. Observabilidade

O [monitoramento](https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/tree/main/monitoring) contém Blackbox Exporter, Prometheus e dashboard Grafana provisionado. A sonda `GET /saude` coleta `probe_success` (**erros/disponibilidade**) e `probe_duration_seconds` (**latência**) a cada 30 segundos. A sonda sem token em `GET /eu` espera HTTP 401 e acompanha uma falha de autorização já corrigida. O painel mostra disponibilidade média de cinco minutos, latência média, fases da requisição e histórico das sondas. Essas escolhas correspondem aos Golden Signals de erros e latência: falhas de entrada impedem salvar o texto, e demora degrada salvamento e pedidos de apoio.

`/saude` é um mock do API Gateway, então não mede a saúde do banco, das Lambdas ou do Bedrock. O registro de implantação informa que os alvos foram gerados para `entrelinhas-dev` em 03/12. Em 07/12, uma cópia isolada da configuração da `main` foi executada contra a API pública de dev: os dois alvos ficaram `UP`, ambos apresentaram `probe_success=1`, a latência de `/saude` foi coletada e o Grafana listou o dashboard provisionado. Ver [evidência da coleta](evidencia-monitoramento-dev-2026-12-07.md). As capturas abaixo registram os alvos `UP` e o dashboard com séries reais em 07/12/2026. A coleta local é temporária.

![Alvos de dev no Prometheus, ambos UP](evidencias/prometheus-targets-dev-2026-12-07.png)

*Figura 1 — Prometheus: sondas de `/saude` e `/eu` com estado `UP`.*

![Dashboard do Grafana com disponibilidade e latência de dev](evidencias/grafana-dashboard-dev-2026-12-07.png)

*Figura 2 — Grafana: disponibilidade, latência, fases da requisição e resposta das sondas.*

## Checklist de evidências para anexar ao PDF

| Etapa | Evidência disponível | Complemento necessário |
|---|---|---|
| 1 e 8 | Tags, SHAs e histórico Git; acesso da professora confirmado pelo grupo | Captura da permissão, se exigida pela avaliação |
| 2 | Fluxo e dívida descritos acima; código e testes | Trecho anotado do fluxo na tag inicial |
| 3 e 7 | Comparação reproduzida e JSONs do Ruff/radon por tag | Revisão da interpretação pelo grupo |
| 4 e 6 | Workflows, registro do deploy, smoke test 7/7 e CI verde em push de branch | Abrir o PR, registrar sua CI e confirmar com a professora se a implantação por tag atende ao item 4 |
| 5 | PRs e registro da T87 | Capturas dos diffs e checks dos PRs |
| 9 | Configuração, coleta em dev, captura dos alvos `UP` e dashboard com séries reais | Revisão da interpretação pelo grupo |

## Limites desta revisão

O acesso da professora foi confirmado pelo grupo, mas não foi verificado por esta sessão. O conector GitHub confirmou as execuções verdes citadas, mas recusou a criação do PR com HTTP 403 (`Resource not accessible by integration`). A branch está publicada e a descrição do PR foi preparada para abertura pelo grupo. O dashboard foi confirmado pela API do Grafana local e capturado visualmente. Este relatório distingue fatos visíveis no Git, resultados registrados pela equipe e evidências que ainda precisam ser capturadas. Revisão humana do PDF e decisão sobre a versão a entregar: pendentes.

## Acesso e smoke test em dev

Aplicação: **https://damx17z8e3kib.cloudfront.net**. Contas de avaliação: `professor.teste@example.com` (grupo professores) e `estudante.teste@example.com` (grupo estudantes). O administrador cria as contas; no primeiro acesso, a aplicação pode solicitar uma nova senha. As senhas constam apenas da cópia privada do relatório destinada ao grupo e à professora, nunca do repositório.

Em 07/12/2026, sem criar nem alterar dados: o site respondeu HTTP 200; `/saude` respondeu 200; `/eu` sem token respondeu 401; os dois perfis autenticaram com sucesso. Para professor, `GET /eu`, `/turmas` e `/atividades` responderam 200 (quatro itens nas duas listas). Para estudante, `GET /eu` e `/atividades` responderam 200 (quatro atividades), e `GET /turmas` respondeu 403, coerente com o acesso por perfil. Não foi feita troca de senha nem submissão de produção. Ver [tabela de resultados](evidencia-smoke-dev-2026-12-07.md). A configuração de `hml` não possui contas permanentes; o smoke test automatizado da tag `v2.0.0` passou 7/7 e apagou as contas sintéticas.

## Uso de IA

Este relatório e as evidências textuais desta branch foram organizados com apoio do Codex. As medidas estáticas foram geradas pelas ferramentas indicadas; o grupo deve revisar a interpretação, a redação e os dados de acesso antes da entrega.
