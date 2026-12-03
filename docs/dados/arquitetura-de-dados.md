# Arquitetura de dados

| Campo | Valor |
|---|---|
| Versão | 1.0 |
| Data | 02/12/2026 |
| Autor | Danilo Galvão, com apoio de IA (Claude Code, Claude Opus 5.5) |
| Revisor | A definir no PR |
| Estado | Em revisão |
| Tarefa | T75 (#81) |
| Conformidade | Persistência de Dados: P03, P04, P05, P08, P09, P13, P14, P15, C1 e C2 (T-P01) |
| Relacionados | [ADR-011 — Persistência poliglota](../arquitetura/adr/ADR-011-persistencia-poliglota.md) · [Modelo ER e dicionário](modelo-er-e-dicionario.md) · [Migrações e rollback](migracoes-e-rollback.md) |

## 1. Visão geral

O sistema guarda dados em três lugares, cada um escolhido pelo tipo de dado e pela forma de acesso. Essa escolha é a **persistência poliglota** (ADR-011):

| Armazenamento | Guarda | Por quê |
|---|---|---|
| **PostgreSQL** (RDS, privado na VPC) | Quem, o quê e quando: usuários, turmas, matrículas, atividades, produções, o índice das versões e dos pedidos, transições de etapa, colagens, conexões WebSocket | Relações com integridade referencial, consultas com junção (acompanhamento do professor, indicadores), transações e permissões por coluna para a RN04 |
| **S3** (bucket versionado) | O conteúdo: cada versão do texto e cada pedido de apoio | Objetos de tamanho variável, versionamento nativo (nada é sobrescrito), e o evento de criação do objeto dispara o processamento |
| **DynamoDB** | O que o assistente respondeu em cada pedido | Leitura e gravação por chave conhecida, gravação condicional idempotente e escala sob demanda, sem conexão para gerenciar dentro da Lambda |

No navegador não fica nada além da sessão em memória. O histórico vem do servidor.

## 2. Fluxos de dados

### 2.1 Salvar uma versão (síncrono)

1. O estudante salva (automático, a cada minuto, ou marcando a versão). A Lambda `ingestao` recebe o texto.
2. Ela calcula o `sha256`. Se for igual ao da última versão automática, não grava nada.
3. Grava o conteúdo em `producoes/{id}/conteudo.json` no S3 e recebe um `VersionId` novo.
4. Grava em `versoes` o número, a etapa, o `VersionId`, o hash e os contadores. Isso acontece na transação do PostgreSQL que também trava a produção (`SELECT … FOR UPDATE`), para dois salvamentos simultâneos não pegarem o mesmo número.

### 2.2 Pedir apoio (assíncrono, *claim-check*)

```mermaid
flowchart LR
  E[Estudante] -->|POST /producoes/id/apoios| I[Lambda ingestao]
  I -->|1. versão e índice do pedido| PG[(PostgreSQL)]
  I -->|2. pedidos/prod/interacao.json| S3[(S3 versionado)]
  S3 -->|evento de criação| SNS[SNS] --> SQS[SQS + DLQ]
  SQS --> P[Lambda processador]
  P -->|lê o pedido e a versão exata| S3
  P -->|catálogo + texto numerado| B[Bedrock]
  P -->|3. orientações| DY[(DynamoDB Interacoes)]
  P -->|4. status CONCLUIDA| PG
  P -->|5. aviso| WS[WebSocket]
  E -->|GET /producoes/id/apoios| C[Lambda consulta]
  C --> PG
  C --> DY
```

**Claim-check.** O texto não viaja pela fila. O SNS e o SQS carregam só o evento do S3: o bucket, a chave e o `VersionId`. O processador lê a versão exata do objeto. A mensagem fica pequena, abaixo do limite do SQS, e o texto do aluno não se espalha pelos serviços de mensageria.

## 3. Consistência e transações

| Situação | O que acontece | Tratamento |
|---|---|---|
| S3 e PostgreSQL não formam transação | Uma versão pode ser gravada no S3 e falhar no PostgreSQL | O objeto fica sem índice e não aparece no histórico. Como nada é apagado (RN04), sobra só uma versão órfã no S3. A reconciliação está na T107 |
| O processador pode chegar antes do índice do pedido | O S3 dispara o evento antes de a transação do PostgreSQL terminar | O processador recusa ("pedido ainda não registrado"), e o SQS entrega de novo depois do tempo de visibilidade |
| Entrega repetida pelo SQS | O mesmo pedido é processado duas vezes | Gravação condicional no DynamoDB (`attribute_not_exists`); a segunda entrega confere que o item é o mesmo |
| Sem resposta | O modelo falha ou a mensagem vai para a DLQ | O pedido fica `PROCESSANDO` e vira `INDISPONIVEL` depois de 30 min; o estudante continua escrevendo (RNF08) |
| Aviso WebSocket perdido ou repetido | A conexão caiu ou o aviso foi enviado duas vezes | O aviso só manda consultar, e o frontend também consulta a cada 10 s |

O resultado é **consistência eventual** entre os três armazenamentos, com o PostgreSQL como fonte da verdade sobre o que existe. Uma versão só existe se estiver em `versoes`, e um apoio só existe se estiver em `interacoes`.

## 4. Integração baseada em dados

- **Troca de arquivos (P13):** o objeto no S3 é o contrato entre a ingestão e o processador. O formato do JSON do pedido está em `modelo-er-e-dicionario.md`, seção 4.1.
- **Dados compartilhados (P14):** `ingestao`, `consulta` e `processador_bedrock` usam as mesmas tabelas e o mesmo usuário de banco.
- **Riscos (P15):**
  - **acoplamento ao esquema:** uma mudança de coluna afeta as três Lambdas ao mesmo tempo, por isso as migrações só acrescentam e são testadas com o fluxo completo;
  - **ordem dos eventos:** o S3 não garante a ordem, e cada evento cita a versão exata;
  - **duplicidade:** tratada pela gravação condicional.

## 5. Segurança e privacidade

- O banco fica em sub-rede privada. A conexão usa token IAM no lugar de senha e TLS `verify-full`.
- As consultas são sempre parametrizadas, e toda leitura filtra pelo dono: o estudante pelo `sub`, o professor pela turma.
- Os dados pessoais diretos (nome e e-mail) ficam só no PostgreSQL (`usuarios` e `matriculas`). S3, DynamoDB, filas e logs só têm identificadores aleatórios. O texto enviado ao Bedrock passa antes por `omitir_identificadores`.
- Cada ambiente (`dev`, `hml`) tem o próprio banco na mesma instância.

## 6. Backup e recuperação

| Armazenamento | Proteção |
|---|---|
| PostgreSQL | Backup automático diário (retenção de 1 dia), snapshot final ao apagar a instância e snapshot manual antes de cada migração (`migracoes-e-rollback.md`) |
| S3 | Versionamento (toda versão fica guardada), `DeletionPolicy: Retain`, e as Lambdas não têm permissão de exclusão |
| DynamoDB | PITR (restauração para qualquer ponto dos últimos 35 dias) e `DeletionPolicy: Retain` |

## 7. Uso de IA

Texto feito com apoio do Claude Code (Claude Opus 5.5), a partir do código e do design de 19/11, e revisado por Danilo Galvão.
