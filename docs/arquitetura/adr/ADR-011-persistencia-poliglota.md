# ADR-011 — Persistência poliglota: PostgreSQL, S3 e DynamoDB

| Campo | Valor |
|---|---|
| Versão | 1.0 |
| Data | 02/12/2026 |
| Autor | Danilo Galvão, área D (redação com apoio de IA; ver "Uso de IA") |
| Revisores | Felipe Nunes, Luiz Augusto Godinho (pendente) |
| Estado | Proposto |
| Relaciona-se a | ADR-010 (reengenharia serverless em Python); design de 19/11/2026, seção 3 e decisões D2 e D4 |
| Tarefa | T75 (issue #81) |

Modelo do Apêndice A do plano mestre v1.2.

## Contexto

O plano v1.2 previa um único PostgreSQL, acessado por JPA, para tudo: texto, versões e interações. A reengenharia (ADR-010) levou o sistema para Lambdas na AWS, e cada tipo de dado passou a ser guardado onde a arquitetura já precisava dele:
- o texto entra no S3, porque o evento do S3 dispara o processamento;
- as sugestões do assistente vão para o DynamoDB;
- os metadados ficam no PostgreSQL.

A escolha existia na prática desde 11/11/2026, mas nunca tinha sido escrita nem justificada (matriz de Persistência, P03 e P08).

Os dados têm necessidades diferentes:
- **Relações e regras:** turma → atividade → produção → versão. O professor consulta com junções, e a RN04 exige que a aplicação não consiga alterar nem apagar o histórico.
- **Conteúdo:** textos de até 100 kB por versão, muitas versões por produção (salvamento a cada minuto), todas guardadas para sempre.
- **Respostas do assistente:** gravadas uma vez por pedido, lidas pela chave, por uma Lambda que não deve depender de conexão de banco para gravar o resultado.

## Alternativas consideradas

| Alternativa | Vantagens | Por que não |
|---|---|---|
| **Só PostgreSQL** (texto em `text` ou `bytea`, interações em tabela) | Uma transação para tudo; uma tecnologia só | Cada versão repetiria o texto inteiro dentro do banco, que é o recurso mais caro e o único que precisa ser ligado e desligado. O processamento assíncrono precisaria de outro gatilho (fila escrita pela aplicação ou *polling*). O texto passaria pelas mensagens ou exigiria mais uma consulta |
| **Só DynamoDB** | Sem servidor de banco; custo por uso | Sem junções nem restrições: o acompanhamento do professor e os indicadores virariam várias leituras e código. A RN04 dependeria só de IAM por item. A disciplina pede SQL |
| **S3 + DynamoDB, sem PostgreSQL** | Tudo gerenciado e sem VPC | Os mesmos problemas de relações e integridade da alternativa anterior |
| **PostgreSQL + S3 + DynamoDB** (escolhida) | Cada dado no armazenamento que combina com ele | Três tecnologias para operar e consistência eventual entre elas |

## Decisão

Adotar **persistência poliglota**, com o PostgreSQL como fonte da verdade sobre o que existe:

1. **PostgreSQL** guarda entidades, relações e índices: o que existe, de quem é e quando aconteceu. Uma versão ou um apoio só existe se estiver indexado aqui.
2. **S3 versionado** guarda o conteúdo (versões do texto e pedidos), referenciado pelo `VersionId`. O evento de criação de `pedidos/` é o gatilho do processamento (D2), no padrão ***claim-check***: a fila carrega a referência, não o texto.
3. **DynamoDB** guarda o resultado de cada interação (D4), com chave `id_producao` + `id_interacao` e gravação condicional idempotente.

## Consequências

**Positivas:**
- O banco relacional fica pequeno. O que cresce com o uso (o texto) fica no S3, que é mais barato e tem versionamento nativo.
- A RN04 tem duas camadas: permissões por tabela e coluna no PostgreSQL e versionamento sem exclusão no S3.
- O processamento é desacoplado e reprocessável. A DLQ guarda o evento, e o objeto continua no S3.
- Os dados pessoais diretos ficam num lugar só, o PostgreSQL, o que facilita a retenção e a exclusão (T-P12).

**Negativas e como são tratadas:**
- **Sem transação entre os armazenamentos:** pode sobrar objeto sem índice ou pedido `PROCESSANDO`. A ordem de gravação, o status `INDISPONIVEL` e a reconciliação da T107 tratam isso (`docs/dados/arquitetura-de-dados.md`, seção 3).
- **Três backups diferentes:** snapshot do RDS, versionamento do S3 e PITR do DynamoDB. Um restore completo e consistente para um mesmo ponto no tempo não é trivial. O restore ensaiado fica na T73.
- **Mais coisa para a equipe aprender e operar,** mitigada pelo SAM, que define tudo como código.

## Conformidade

| Disciplina | Itens |
|---|---|
| Persistência de Dados | P03 (SQL e NoSQL com justificativa), P04 (arquivo), P08 (padrão identificado), P09 (consistência), C2 (escolha da estratégia) |
| Implantação e Entrega | Infraestrutura como código dos três armazenamentos em `infra/template.yaml` e `infra/pre-requisitos.yaml` |

## Notas

- O fluxo inicial (`revisoes`, `redacoes/`, tabela `Sugestoes`) segue o mesmo padrão e continua ativo por compatibilidade.
- Se o volume crescer, a primeira revisão desta decisão é o custo do RDS ligado o tempo todo. A alternativa seria o Aurora Serverless, que mantém o SQL.

## Uso de IA

Redigido com apoio do Claude Code (Claude Opus 5.5) a partir do código, do design de 19/11 e da matriz de conformidade; revisado por Danilo Galvão.
