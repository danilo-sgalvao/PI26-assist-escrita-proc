# Migrações, refatoração de banco e rollback do PostgreSQL

| Campo | Valor |
|---|---|
| Versão | 1.0 |
| Data | 02/12/2026 |
| Autor | Danilo Galvão, com apoio de IA (Claude Code, Claude Opus 5.5) |
| Revisor | A definir no PR |
| Estado | Em revisão |
| Tarefas | T74 (#80); parte da T73 (#79): reversão e backup, sem a ferramenta de migração |
| Conformidade | Persistência de Dados: P16 a P20, C3 e C5 (T-P06); P12 e T-P10 em parte |

## 1. Como o esquema evolui

As migrações ficam em `infra/migrations/`, numeradas e versionadas no Git. O `infra/scripts/preparar-banco.sh` aplica todas, em ordem, no banco de cada ambiente (`entrelinhas_dev` e `entrelinhas_hml`), e depois configura o usuário da aplicação (`usuario-aplicacao.sql`). Como ainda não há tabela de histórico (ferramenta da T73), **toda migração precisa poder rodar de novo sem erro nem efeito** (`IF NOT EXISTS`, `ON CONFLICT DO NOTHING`, restrição criada só se não existir). Um teste da CI reaplica todas e confere que nada muda.

| Migração | O que faz | Tipo de evolução |
|---|---|---|
| `001_inicial.sql` | `revisoes` e `conexoes` do fluxo inicial | Esquema inicial |
| `002_escrita_processual.sql` (#149) | Usuários, turmas, matrículas, atividades, produções, versões, transições, colagens e interações | **Evolutiva**: 9 tabelas novas, sem mexer nas da `001` |
| `003_refatoracao_etapas_e_versoes.sql` | Tabela de referência `etapas` e chaves estrangeiras das etapas e das versões citadas | **Refatoração de banco** com migração de dados |

## 2. Refatorações da 003 (catálogo de Ambler e Sadalage)

### 2.1 *Add Lookup Table* (refatoração de qualidade de dados)

**Problema.** A etapa do processo (RF17) aparece em seis colunas: `producoes.etapa_atual`, `versoes.etapa`, `transicoes_etapa.de_etapa` e `para_etapa`, `colagens.etapa` e `interacoes.etapa`. Só a primeira tinha `CHECK`. As outras aceitavam qualquer texto, e um erro de digitação no código ficaria gravado para sempre no histórico, que é imutável (RN04).

**Mecânica aplicada:**
1. criar `etapas (codigo, ordem, nome)`;
2. carregá-la com as quatro etapas da ERS;
3. conferir os dados existentes;
4. criar uma chave estrangeira de cada coluna para `etapas.codigo`.

**Período de transição.** O `CHECK` antigo de `producoes.etapa_atual` continua valendo junto com a chave estrangeira. A remoção dele fica para uma migração futura, depois que a chave estrangeira estiver aplicada e conferida nos dois ambientes. A coluna `ordem` permite validar no banco, numa evolução futura, a regra de avançar ou voltar uma etapa por vez, que hoje está só no código.

### 2.2 *Add Foreign Key Constraint* (refatoração de integridade referencial)

**Problema.** `transicoes_etapa` e `interacoes` guardam `(producao_id, versao_numero)`, a versão marcada na transição e a versão lida pelo assistente, sem garantir que essa versão exista em `versoes`.

**Mecânica aplicada:**
1. conferir que toda linha existente cita uma versão real;
2. criar as chaves estrangeiras para `versoes (producao_id, numero)`;
3. criar índices nas colunas que referenciam.

## 3. Migração de dados

A `003` não altera nenhuma linha do histórico. A parte de dados é feita em três passos:

- **Carga:** as quatro etapas entram em `etapas`, com ordem e nome.
- **Conferência:** antes de criar qualquer restrição, a migração conta as linhas com etapa fora da tabela e as que citam versão inexistente. Se houver alguma, ela para com `RAISE EXCEPTION` e desfaz tudo. Para o histórico, essa é a escolha certa: com RN04, um dado inválido precisa ser examinado por alguém, e não corrigido em silêncio pela migração.
- **Dados do fluxo inicial (`revisoes`):** não são migrados para `producoes` e `versoes`. Eles não têm atividade nem e-mail, que o modelo novo exige, e inventar esses valores criaria dados falsos. Ficam consultáveis pelo `GET /producoes/{id}`, que tenta o modelo novo e, se não acha, cai no fluxo antigo (*Parallel Change*). A remoção fica para quando nenhuma stack usar o fluxo antigo.

## 4. Reversão (rollback de esquema)

`infra/migrations/reverter/003_reverter.sql` desfaz a `003`. Ele remove as oito restrições, os dois índices e a tabela `etapas`, numa transação, **sem apagar dados da aplicação**. O arquivo fica numa subpasta para o `preparar-banco.sh` não o aplicar.

O procedimento, no CloudShell em VPC, com o usuário de migração:

1. **Snapshot antes de qualquer mudança de esquema** (backup, SWEBOK 16.6.7):

   ```bash
   aws rds create-db-snapshot --db-instance-identifier entrelinhas-base-postgres \
     --db-snapshot-identifier antes-003-$(date +%Y%m%d-%H%M)
   aws rds wait db-snapshot-available --db-snapshot-identifier <nome>
   ```

2. **Reverter só o esquema:** `psql -v ON_ERROR_STOP=1 -f infra/migrations/reverter/003_reverter.sql` no banco do ambiente. Para reaplicar, basta rodar o `preparar-banco.sh` de novo.
3. **Se os dados também precisarem voltar:** restaurar o snapshot numa instância nova (`aws rds restore-db-instance-from-db-snapshot`) e trocar o `DatabaseHost` no deploy. O snapshot cobre os bancos de todos os ambientes da instância.

O backup automático do RDS (retenção de 1 dia, `infra/pre-requisitos.yaml`) continua valendo. O snapshot manual guarda o ponto exato antes da migração e só some quando alguém o apaga.

## 5. Evidências

Os testes `infra/tests/test_migracoes.py` rodam na CI contra um PostgreSQL 16:

| Teste | O que prova |
|---|---|
| `test_carrega_as_etapas_da_ers_na_ordem_T74` | Carga da tabela de referência |
| `test_add_lookup_table_recusa_etapa_fora_da_tabela_T74` | *Add Lookup Table* |
| `test_add_foreign_key_recusa_transicao_para_versao_inexistente_T74` | *Add Foreign Key Constraint* |
| `test_migracoes_rodam_de_novo_sem_duplicar_nem_alterar_dados_T74` | Idempotência (P16) |
| `test_conferencia_para_a_migracao_se_houver_dado_invalido_T74` | A migração de dados para em vez de corrigir o histórico |
| `test_reversao_remove_restricoes_sem_apagar_dados_e_permite_reaplicar_T74` | Reversão (P20) |
| `test_aplicacao_so_le_a_tabela_de_etapas_T74` | Usuário da aplicação sem `INSERT` em `etapas` |

O fluxo completo da escrita (`test_escrita_integrada.py`) passa com as restrições novas, o que mostra que a aplicação já gravava só valores válidos.

## 6. O que ainda falta (T73)

- Uma ferramenta de migração com tabela de histórico (yoyo, Alembic ou sqitch), para não depender da idempotência de cada arquivo.
- O ensaio de restauração do snapshot, registrado no `infra/registro-implantacao.md`.

## 7. Uso de IA

Migração, testes e texto feitos com apoio do Claude Code (Claude Opus 5.5) e revisados por Danilo Galvão.
