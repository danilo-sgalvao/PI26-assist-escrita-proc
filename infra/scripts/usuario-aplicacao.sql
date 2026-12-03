-- Usuário da aplicação autenticado por IAM (rds_iam). Específico do RDS: não é migração.
-- Rodar depois das migrações, com o usuário de migração. Uso: psql -v app=<usuario> -f usuario-aplicacao.sql
SELECT format('CREATE ROLE %I LOGIN', :'app')
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = :'app') \gexec

SELECT format('GRANT rds_iam TO %I', :'app') \gexec
SELECT format('GRANT USAGE ON SCHEMA public TO %I', :'app') \gexec

-- Remove privilégios amplos concedidos por execuções anteriores deste script.
SELECT format('REVOKE UPDATE, DELETE ON ALL TABLES IN SCHEMA public FROM %I', :'app') \gexec
SELECT format('ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE UPDATE, DELETE ON TABLES FROM %I', :'app') \gexec

-- RN04: versões, transições e colagens são somente append-only para a aplicação.
SELECT format('GRANT SELECT, INSERT ON ALL TABLES IN SCHEMA public TO %I', :'app') \gexec
SELECT format('ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT ON TABLES TO %I', :'app') \gexec
SELECT format('GRANT UPDATE ON revisoes, usuarios, matriculas, producoes TO %I', :'app') \gexec
SELECT format('GRANT UPDATE (status, categoria, recusa, bloqueada, concluida_em) ON interacoes TO %I', :'app') \gexec
-- Tabela de referência da 003: a aplicação só lê as etapas.
SELECT format('REVOKE INSERT ON etapas FROM %I', :'app') \gexec
-- O $connect do WebSocket grava com INSERT ... ON CONFLICT DO UPDATE SET aluno_sub, que exige UPDATE
-- nessa coluna mesmo quando não há conflito (DEF-003). As outras colunas continuam sem UPDATE.
SELECT format('GRANT UPDATE (aluno_sub) ON conexoes TO %I', :'app') \gexec
SELECT format('GRANT DELETE ON conexoes TO %I', :'app') \gexec
