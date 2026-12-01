# Incremento: processo de escrita processual

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 01/12/2026 |
| Autor | Enzo, com apoio de IA (OpenAI Codex) |
| Revisor | Pendente |
| Estado | Implementado e validado localmente; pendente de revisão e implantação |

## Escopo e design

Esta implementação cobre o fluxo principal do estudante descrito em `docs/arquitetura/modelo-de-dados-e-api.md`: aceitar o termo, abrir uma atividade da turma, planejar, escrever, revisar, reescrever, salvar versões automáticas a cada minuto, marcar versões, pedir apoio, comparar versões e submeter a produção final. O professor pode criar turmas e atividades, matricular estudantes com registro do consentimento do responsável, acompanhar a produção e consultar indicadores.

A técnica de refatoração **Extract Component** da branch `refactor/T87-editor-componentes` é a base desta branch. O fluxo anterior (`POST /producoes` e revisões isoladas) segue disponível para clientes existentes; a nova interface utiliza as rotas de escrita processual. As novas rotas usam as mesmas Lambdas de ingestão e consulta, com o roteamento em `infra/lambdas/escrita.py`.

### Componentes e dados

- `frontend/src/pages/ProcessoEscrita.tsx` e `frontend/src/api/processo.ts`: telas e cliente tipado. O texto editado fica em memória até o salvamento; o histórico vem do servidor.
- `infra/migrations/002_escrita_processual.sql`: usuários, turmas, matrículas, atividades, produções, versões, transições, colagens e interações. Não remove as tabelas anteriores.
- PostgreSQL guarda propriedade, status, número e índice da versão. S3 versionado guarda `producoes/{id}/conteudo.json` e `pedidos/{id}/{interacao}.json`. DynamoDB `Interacoes` guarda as orientações.
- O bucket publica eventos apenas para `redacoes/` (fluxo anterior) e `pedidos/` (novo fluxo). Salvar uma versão não aciona o modelo.
- O pedido de apoio grava a versão de referência, a interação e o objeto S3. S3 → SNS → SQS → processador lê a versão exata, envia texto numerado e pedido ao Bedrock, confere os códigos e posições, grava a orientação no DynamoDB e conclui a interação no PostgreSQL. O cliente recebe aviso por WebSocket e também consulta pedidos pendentes a cada dez segundos quando necessário.

### Migração e refatoração de banco

A migração `002` aplica **Introduce Column Constraint** (catálogo de refatorações de banco de Ambler): restringe `perfil`, `etapa_atual`, `status` e `tipo` com `CHECK`, além da restrição única de produção por estudante e atividade. Isso desloca regras de integridade para o banco e impede estados inválidos mesmo se uma Lambda falhar. O script de permissões retira `UPDATE` e `DELETE` das tabelas append-only, inclusive de papéis que receberam as concessões amplas da versão inicial.

Registros de demonstração em `revisoes` não são convertidos automaticamente: eles não têm vínculo com turma ou atividade, que são obrigatórios no novo modelo. Inventar esse vínculo mudaria o significado do histórico. A tabela e a consulta antiga permanecem acessíveis ao dono; antes de aposentar o fluxo antigo, a equipe deve inventariar esses registros e decidir a retenção ou uma migração contextual com o professor.

### Erros e limites

- Perfil de professor vem do grupo Cognito `professores`. Usuários existentes sem grupo são tratados como estudantes durante a migração. Acesso a atividade ou produção de outra pessoa retorna 404.
- Escrita exige aceite do termo; mudança de etapa só ocorre entre etapas adjacentes. Submissão exige `REESCREVER` e bloqueia edição posterior. O prazo é conferido ao iniciar e ao submeter.
- As permissões SQL da aplicação negam `UPDATE`/`DELETE` em `versoes`, `transicoes_etapa` e `colagens`; `interacoes` aceita alteração somente nas colunas de resultado. O corpo JSON e o conteúdo de versão têm limite de 100.000 bytes. O mesmo conteúdo não cria nova versão automática. Versão marcada é sempre registrada para preservar a decisão do estudante.
- O pedido que solicita redação pelo assistente recebe uma recusa fixa. A saída do modelo continua limitada ao catálogo; uma saída inválida produz orientação de reserva e marca a interação como bloqueada.
- Pedidos ainda `PROCESSANDO` depois de 30 minutos passam a `INDISPONIVEL` na próxima consulta. O objeto da DLQ permanece para investigação e reprocessamento.

## Implantação

1. Fazer backup/snapshot do PostgreSQL e revisar o changeset da stack; a nova tabela tem `DeletionPolicy: Retain` e não substitui `Sugestoes`.
2. Aplicar `infra/migrations/002_escrita_processual.sql` com o usuário de migração. Em seguida, executar `infra/scripts/usuario-aplicacao.sql` para conceder acesso às novas tabelas ao usuário da aplicação.
3. Validar e implantar `infra/template.yaml` na **região us-east-2** do projeto. A stack cria os grupos Cognito e a tabela `Interacoes`, adiciona rotas e permissão específica para os prefixos S3. Incluir professores no grupo `professores` e estudantes no grupo `estudantes` por um administrador autorizado. Não atribuir permissões IAM humanas por esta implementação.
4. Construir e publicar o frontend com as variáveis `VITE_*` da stack; enviar assets com cache imutável e `index.html` por último com `no-cache`, conforme `infra/README.md`.
5. Testar com dados sintéticos: professor cria turma/atividade, matricula, estudante aceita termo, salva, pede apoio, compara e submete. Confirmar que outro estudante recebe 404 e que a edição da produção submetida retorna 409.

A migração e a implantação **não foram executadas no projeto AWS** nesta branch. A integração real com Cognito, Bedrock, SNS/SQS, S3 e DynamoDB ainda exige teste após o deploy. Nenhum recurso AWS foi criado durante o desenvolvimento.

## Evidências locais

- `npm run lint`, `npm run build`, `npm test`: 12 testes passando.
- `python -m unittest discover -s infra/tests -v` com PostgreSQL 16 descartável: 22 testes passando, incluindo fluxo novo, legado e negação de `UPDATE`/`DELETE` no histórico.
- `ruff check infra/lambdas infra/tests/test_escrita_integrada.py`: sem achados.
- `cfn-lint infra/template.yaml` e `sam validate --lint --template-file infra/template.yaml --region us-east-2`: template válido.

## Limitações para revisão

- O catálogo `previa-0.1` ainda depende da revisão pedagógica T89. A recusa de pedidos de escrita usa regra determinística conservadora e precisa de exemplos adversariais antes de dados reais. E-mails, CPF e telefones explícitos são omitidos do payload do modelo; nomes livres no texto podem escapar dessa filtragem, então não há garantia absoluta de anonimização de conteúdo digitado pelo estudante.
- A comparação mostra as versões lado a lado por palavra e pontuação. Os trechos apontados pelo apoio são destacados na versão de referência, que pode ser aberta a partir da orientação.
- O teste integrado usa S3, DynamoDB e gateway simulados. Não demonstra latência, permissões IAM efetivas nem desempenho do modelo em produção.
- A migração foi projetada para ser reaplicável, mas o projeto ainda não tem ferramenta de controle de versão de migrações (T73).

## Declaração de uso de IA

OpenAI Codex auxiliou na implementação, redação deste documento e criação de testes. Os resultados foram conferidos por lint, compilação, testes e leitura do diff. A revisão humana e a validação em AWS seguem pendentes.
