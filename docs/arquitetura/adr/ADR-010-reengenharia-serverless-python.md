# ADR-010 — Reengenharia do backend: de monólito Java/Spring para AWS SAM com Lambdas em Python

| Campo | Valor |
|---|---|
| Versão | 1.0 |
| Data | 30/11/2026 (versão inicial: 26/11/2026) |
| Autor | Luiz Augusto Godinho, área A (redação com apoio de IA; ver "Uso de IA") |
| Revisores | Danilo Galvão, Felipe Nunes, Enzo Machado (pendente) |
| Estado | **Aceito** em 19/11/2026 |
| Substitui | ADR-001, ADR-002, ADR-003 e ADR-005 do plano v1.2 (seção 6.8), e o ADR-007 na parte da linguagem |
| Registro de mudança | [MUD-001 — Reengenharia para serverless (adaptativa)](../../manutencao/MUD-001-reengenharia-serverless.md) |
| Tarefa | T66 (issue #72) |

Modelo do Apêndice A do plano mestre v1.2: contexto, alternativas consideradas, decisão, consequências, conformidade e notas.

## Contexto

**O que o plano previa.** O plano mestre v1.2 (seções 1.3 e 6) definia um cliente-servidor com SPA React e **monólito modular em Java 25 + Spring Boot 4**, com Spring Data JPA/Hibernate sobre PostgreSQL, migrações Flyway, sessão com cookie HttpOnly (Spring Security), Spring AI para o LLM e Docker Compose para a implantação (ADR-001 a ADR-005). A restrição **RT-01 (Fato)** dizia: "persistência e acesso a dados em Java", vinda do enunciado.

**O que foi feito.** Em 11/11/2026 entraram na `main`, sem PR, os commits que trocaram essa arquitetura por uma **serverless, assíncrona e orientada a eventos na AWS**, definida em AWS SAM (`infra/template.yaml`):

- Cognito com JWT (autorizador Cognito na API REST, autorizador Lambda no WebSocket);
- API Gateway REST e WebSocket, estágio `v1`;
- cinco Lambdas em **Python 3.12** (`ingestao`, `consulta`, `conexao_websocket`, `autorizador`, `processador_bedrock`), com `comum.py` concentrando a conexão ao PostgreSQL (`psycopg` 3, autenticação IAM, TLS `verify-full`);
- S3 versionado para o texto (`redacoes/<id>.txt`), RDS PostgreSQL para metadados (`revisoes`, `conexoes`), DynamoDB para as sugestões;
- S3 → SNS → SQS (com DLQ) → processador → Bedrock (API Converse);
- SPA em S3 privado entregue pelo CloudFront.

O commit `8c57bf3` (`refactor(apoio): substitui gateway Java por processador Lambda`) apagou o último código Java (gateway do Bedrock e seu teste, 260 linhas).

**Decisões que este ADR registra:**

- **16/11/2026 (Danilo):** a arquitetura e o design já iniciados no repositório são os permanentes, mesmo onde diferem do plano v1.2.
- **19/11/2026 (Danilo):** persistência e acesso a dados em **Python**, nas Lambdas (`psycopg` e `boto3`), **sem Java**. Substitui a RT-01 e já está aprovada, sem consulta pendente ao professor.
- **19/11/2026 (equipe):** decisões D1–D5 e fatias 1–5 de `docs/arquitetura/modelo-de-dados-e-api.md`, todas escritas sobre a arquitetura serverless em Python (por exemplo, D5: comparação de versões no servidor com `difflib`).

**Forças e riscos.**

- O `infra/README.md` avisa que o acesso ao PostgreSQL em Python "diverge da exigência Java dos documentos anteriores" e que "a equipe deve registrar a decisão". Este ADR é esse registro.
- O enunciado e a RT-01 pediam persistência em Java. A decisão de 19/11/2026 substitui essa restrição, e este ADR registra a mudança também para a disciplina **Software para Persistência de Dados** (`docs/conformidade/02-software-para-persistencia-de-dados.md`, seção 5, T-P00).
- Para **Manutenção de Software**, a troca é a evidência mais forte de manutenção **adaptativa** e de reengenharia (`docs/conformidade/01-manutencao-de-software.md`, M02, M10, M16, T-M03), mas só conta se registrada.
- **Cronograma fixo (B12):** 6 semanas, 10 h por pessoa por semana, 5 h de reserva no total. Qualquer opção que reescreva código precisa caber aí.
- Requisitos ligados: RF16, RF21 e RF22 (turmas, termo e perfis, que dependem da camada de dados), RN04 (histórico imutável), RNF03 e RNF04 (acesso e privacidade), RNF16 (manutenibilidade, acrescentado pelo plano). A ERS v2 **não** fixa linguagem: a exigência de Java só aparece no enunciado e no plano.

## Alternativas consideradas

A opção 1 foi a escolhida. As opções 2 e 3 foram consideradas e descartadas. Esforços *(sugeridos)*, estimados sobre o código atual (cinco Lambdas, uma migração, quatro arquivos de teste) e sobre as tarefas T73–T79 do backlog (`docs/gestao/backlog-pendente.md`, PR #69).

| # | Opção | Vantagens | Desvantagens e riscos | Custo *(sugerido)* | Risco |
|---|---|---|---|---|---|
| 1 | **(escolhida)** Manter toda a persistência nas Lambdas Python (`psycopg` 3, SQL explícito e parametrizado, `boto3`) | Nenhuma reescrita; mantém D1–D5 e as fatias; uma linguagem só no backend, um só pipeline de teste (T69) e um só *runtime* no SAM; SQL explícito facilita mostrar migração e refatoração de banco (T73, T74) | Diverge do enunciado e do plano v1.2; perde Flyway e JPA como evidência | ≈ 1 h (este registro) | Baixo |
| 2 | **(descartada)** Um agregado em Java: uma ou mais Lambdas Java (Java 21 no SAM, JDBC com token IAM do RDS, Flyway) assumem **turmas e atividades**, que ainda não existem; o resto fica em Python | Cumpre a exigência de Java em código novo, sem reescrever o que funciona; dá um CRUD completo de entidade de negócio (competência C4, T-P08); Flyway pode ser a ferramenta de migração (T73) | Duas linguagens, dois *builds* e duas suítes no CI; regra de autorização (`cognito:groups`, `404`, `TERMO_PENDENTE`) duplicada em Java e Python; *cold start* maior (mitigável com SnapStart); a área C passa de 6,5 h/semana; o código Java existente não serve direto numa Lambda: o gateway do PR #1 e a base de identidade do PR #3 (com a migração `V1__identidade.sql`) são Spring | ≈ 10–14 h a mais que T78 e T79 em Python, mais ≈ 2 h no CI | Médio: estoura a reserva de 5 h; precisa cortar *Should* ou *Could* |
| 3 | **(descartada)** Migrar toda a camada de dados para Java: reescrever `ingestao`, `consulta`, `conexao_websocket` e o acesso a dados do processador, com testes, ou voltar ao monólito Spring | Cumpre a exigência sem discussão; alinha com o plano v1.2 | Reescreve código que funciona e foi testado; invalida a D5 (`difflib`) e parte de D1–D4; perde semanas sem entregar requisito novo; repete a reengenharia no sentido contrário | ≈ 30–40 h | **Alto**: não cabe nas 5 h de reserva e ameaça os *Must* |

## Decisão

**Opção 1:** toda a persistência e o acesso a dados ficam em **Python**, nas Lambdas (`psycopg` 3 e `boto3`), sem Java. As opções 2 e 3 ficam descartadas. A RT-01 passa a ser "persistência em Python nas Lambdas", a registrar no plano v1.3 (T70).

Por quê:

- a reengenharia já aconteceu (11/11/2026) e foi confirmada pela equipe em 16/11 e 19/11/2026; o design de 19/11 (D1–D5, fatias 1–5) foi todo escrito sobre ela;
- a ERS v2 não fixa linguagem: nenhum requisito muda;
- com o cronograma fixo (B12) e 5 h de reserva, só a opção 1 não exige cortar escopo; a opção 2 estoura a reserva, duplica a regra de autorização em duas linguagens e obrigaria a cortar itens *Should* ou *Could*; a opção 3 reescreve o que funciona e não cabe no prazo.

## Consequências

### Positivas

- Fica registrada a mudança mais relevante do projeto, como pede o `infra/README.md`, e ela passa a contar como manutenção adaptativa (MUD-001; [CF-MS] M02, M16).
- O backlog T66–T124 pode seguir na arquitetura implementada sem ambiguidade sobre a linguagem.
- Uma linguagem no backend: menos ferramentas no CI (T69), um *runtime* no SAM, uma suíte de testes (`unittest`).

### Negativas e *trade-offs* aceitos

- Escalabilidade e implantação gerenciadas pela AWS, ao custo de dependência do provedor, deploy cobrado e teste integrado só na conta (os testes locais usam dublês).
- Sem transação entre S3 e PostgreSQL: pode sobrar registro em `PROCESSANDO`; a DLQ precisa de monitoramento; a notificação por WebSocket pode se repetir ou se perder (`infra/README.md`).
- Perdem-se ferramentas do plano: JPA, Flyway, ArchUnit, Spring Security e Spring AI. A ferramenta de migração passa a ser yoyo, Alembic ou sqitch (T73), e a separação entre regra e acesso a dados passa a depender da camada de repositórios (T76).

### Impacto nos documentos

| Documento | Impacto | Como tratar |
|---|---|---|
| **ERS v2** | Nenhum requisito muda: a ERS não fixa linguagem. O RNF04 (dados enviados ao provedor) continua atendido pelo Bedrock e pela decisão D1 | Nada a editar |
| **Plano v1.2** | RT-01; seção 6 inteira (estilo, C4, stack, ADR-001 a 005 e ADR-007 "em Java"); seção 10 (Docker Compose, deploy); seção 13 (critério "três contêineres sobem com um comando", `/api/health` no Compose); riscos R06 e R09 (Spring) | O plano v1.2 **não é editado**. A v1.3 (T70) incorpora este ADR, registrada como MUD perfectiva |
| **`CLAUDE.md`** | Já descreve a arquitetura vigente e cita este ADR como em revisão | Atualizar depois do merge (fora desta tarefa) |
| **Backlog** | T73 (ferramenta de migração em Python), T76–T79 (em Python), T67 (PRs #1–#3, fechados em 29/11/2026) | As issues já refletem a decisão |

## Conformidade

- **Revisão:** o PR deste ADR é revisado por duas áreas além do autor (seção 12.3 do plano, mudança de arquitetura).
- **Código:** nenhuma Lambda de dados em outra linguagem entra sem novo ADR que substitua este. A CI (T69) roda uma só suíte para o backend.
- **Rastreabilidade:** MUD-001 aponta para este ADR; o plano v1.3 (T70) e a documentação final (T123) citam os dois.

## Notas

- **Aprovado por:** Danilo Galvão, 19/11/2026.
- **Verificação na AWS:** na demonstração de 27/11/2026, a persistência em Python rodou na conta com 17 redações sintéticas, autenticação IAM no banco e nenhuma falha (`infra/registro-implantacao.md`, PR #136).
- **RN04 no banco:** o usuário da aplicação não tem permissão de `DELETE` em `revisoes` (`infra/scripts/usuario-aplicacao.sql`). Ainda tem `UPDATE`, usado para mudar o status; as tabelas de versões sem `UPDATE` vêm com a T74.
- **Substituições:** substitui ADR-001 (monólito modular), ADR-002 (portas e adaptadores dentro do monólito), ADR-003 (persistência Java/JPA/Flyway) e ADR-005 (sessão com cookie) do plano v1.2. Substitui também o ADR-007 (similaridade "em Java"), só na parte da linguagem; a técnica (contenção de n-gramas) continua como proposta, e o desenho dela fica para a T101. Os ADR-004 (imutabilidade) e ADR-009 (versões) continuam válidos como princípio; o mecanismo deles passa a ser o versionamento do S3, a permissão do banco e as migrações de T74.
- **Numeração:** ADR-006 (Bedrock) será reescrito num PR novo (issue #73, T67), porque o PR #2 foi fechado em 29/11/2026; ADR-007 a 009 são do plano; ADR-011 (persistência poliglota) é previsto em T75.

## Uso de IA

Redigido com apoio do Claude Code (Anthropic, modelo Claude Opus 5.5) em 26/11/2026, a partir do `CLAUDE.md`, do `infra/README.md`, de `docs/arquitetura/modelo-de-dados-e-api.md`, do plano v1.2, dos documentos de conformidade (PR #68) e do backlog (PR #69). As estimativas de esforço são sugestões e devem ser revisadas pela equipe. A versão 1.0 aplica a revisão de 30/11/2026 do PR #131, também com apoio de IA. A decisão é da equipe.
