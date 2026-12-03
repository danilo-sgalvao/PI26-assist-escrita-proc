-- 003: refatorações de banco sobre o esquema da 002 (T74, #80), do catálogo de Ambler e Sadalage.
--   1. Add Lookup Table: as etapas (RF17) viram a tabela de referência "etapas". Antes, só
--      producoes.etapa_atual tinha CHECK; versoes, transicoes_etapa, colagens e interacoes aceitavam
--      qualquer texto.
--   2. Add Foreign Key Constraint: transicoes_etapa e interacoes citam (producao_id, versao_numero)
--      sem garantir que a versão exista.
-- Migração de dados: carga da tabela de referência e conferência de todas as linhas existentes antes
-- das restrições. Nenhuma linha do histórico é alterada (RN04): se algo não confere, a migração para.
-- Idempotente: o preparar-banco.sh aplica todas as migrações a cada execução.
-- Reversão: infra/migrations/reverter/003_reverter.sql (docs/dados/migracoes-e-rollback.md).

CREATE TABLE IF NOT EXISTS etapas (
    codigo text PRIMARY KEY,
    ordem smallint NOT NULL UNIQUE CHECK (ordem BETWEEN 1 AND 4),
    nome text NOT NULL
);

INSERT INTO etapas (codigo, ordem, nome) VALUES
    ('PLANEJAR', 1, 'Planejar'),
    ('ESCREVER', 2, 'Escrever'),
    ('REVISAR', 3, 'Revisar'),
    ('REESCREVER', 4, 'Reescrever')
ON CONFLICT (codigo) DO NOTHING;

-- Conferência dos dados existentes. A transação inteira é desfeita se houver linha que não confere.
DO $$
DECLARE
    etapas_invalidas bigint;
    versoes_ausentes bigint;
BEGIN
    SELECT count(*) INTO etapas_invalidas FROM (
        SELECT etapa_atual AS etapa FROM producoes
        UNION ALL SELECT etapa FROM versoes
        UNION ALL SELECT de_etapa FROM transicoes_etapa
        UNION ALL SELECT para_etapa FROM transicoes_etapa
        UNION ALL SELECT etapa FROM colagens
        UNION ALL SELECT etapa FROM interacoes
    ) usadas
    WHERE etapa NOT IN (SELECT codigo FROM etapas);
    IF etapas_invalidas > 0 THEN
        RAISE EXCEPTION '003: % linha(s) com etapa fora da tabela etapas; corrija antes de migrar', etapas_invalidas;
    END IF;

    SELECT count(*) INTO versoes_ausentes FROM (
        SELECT producao_id, versao_numero FROM transicoes_etapa
        UNION ALL SELECT producao_id, versao_numero FROM interacoes
    ) citadas
    WHERE NOT EXISTS (SELECT 1 FROM versoes v WHERE v.producao_id = citadas.producao_id AND v.numero = citadas.versao_numero);
    IF versoes_ausentes > 0 THEN
        RAISE EXCEPTION '003: % linha(s) citam versão inexistente; corrija antes de migrar', versoes_ausentes;
    END IF;
END $$;

-- Restrições novas, criadas só se ainda não existirem.
DO $$
DECLARE
    restricao record;
BEGIN
    FOR restricao IN
        SELECT * FROM (VALUES
            ('producoes', 'producoes_etapa_fk', 'FOREIGN KEY (etapa_atual) REFERENCES etapas (codigo)'),
            ('versoes', 'versoes_etapa_fk', 'FOREIGN KEY (etapa) REFERENCES etapas (codigo)'),
            ('transicoes_etapa', 'transicoes_de_etapa_fk', 'FOREIGN KEY (de_etapa) REFERENCES etapas (codigo)'),
            ('transicoes_etapa', 'transicoes_para_etapa_fk', 'FOREIGN KEY (para_etapa) REFERENCES etapas (codigo)'),
            ('colagens', 'colagens_etapa_fk', 'FOREIGN KEY (etapa) REFERENCES etapas (codigo)'),
            ('interacoes', 'interacoes_etapa_fk', 'FOREIGN KEY (etapa) REFERENCES etapas (codigo)'),
            ('transicoes_etapa', 'transicoes_versao_fk', 'FOREIGN KEY (producao_id, versao_numero) REFERENCES versoes (producao_id, numero)'),
            ('interacoes', 'interacoes_versao_fk', 'FOREIGN KEY (producao_id, versao_numero) REFERENCES versoes (producao_id, numero)')
        ) AS r (tabela, nome, definicao)
    LOOP
        IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = restricao.nome) THEN
            EXECUTE format('ALTER TABLE %I ADD CONSTRAINT %I %s', restricao.tabela, restricao.nome, restricao.definicao);
        END IF;
    END LOOP;
END $$;

-- Índices para as chaves estrangeiras novas que não começam por uma chave já indexada.
CREATE INDEX IF NOT EXISTS transicoes_por_versao ON transicoes_etapa (producao_id, versao_numero);
CREATE INDEX IF NOT EXISTS interacoes_por_versao ON interacoes (producao_id, versao_numero);
