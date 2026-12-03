-- Reversão da 003 (T74, #80). Fica fora de infra/migrations/*.sql, então o preparar-banco.sh não a aplica.
-- Uso, com o usuário de migração e depois de um snapshot (docs/dados/migracoes-e-rollback.md):
--   psql -v ON_ERROR_STOP=1 -f infra/migrations/reverter/003_reverter.sql
-- Só remove restrições e a tabela de referência: nenhuma linha de dados da aplicação é apagada.
BEGIN;
ALTER TABLE interacoes DROP CONSTRAINT IF EXISTS interacoes_versao_fk;
ALTER TABLE transicoes_etapa DROP CONSTRAINT IF EXISTS transicoes_versao_fk;
ALTER TABLE interacoes DROP CONSTRAINT IF EXISTS interacoes_etapa_fk;
ALTER TABLE colagens DROP CONSTRAINT IF EXISTS colagens_etapa_fk;
ALTER TABLE transicoes_etapa DROP CONSTRAINT IF EXISTS transicoes_para_etapa_fk;
ALTER TABLE transicoes_etapa DROP CONSTRAINT IF EXISTS transicoes_de_etapa_fk;
ALTER TABLE versoes DROP CONSTRAINT IF EXISTS versoes_etapa_fk;
ALTER TABLE producoes DROP CONSTRAINT IF EXISTS producoes_etapa_fk;
DROP INDEX IF EXISTS interacoes_por_versao;
DROP INDEX IF EXISTS transicoes_por_versao;
DROP TABLE IF EXISTS etapas;
COMMIT;
