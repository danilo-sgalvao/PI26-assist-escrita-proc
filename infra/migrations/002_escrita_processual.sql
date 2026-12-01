-- Fatia de escrita processual. Esta migração preserva revisoes e conexoes da versão inicial.
CREATE TABLE IF NOT EXISTS usuarios (
    sub text PRIMARY KEY,
    email text NOT NULL UNIQUE,
    nome text NOT NULL,
    perfil text NOT NULL CHECK (perfil IN ('ESTUDANTE', 'PROFESSOR')),
    termo_aceito_em timestamptz,
    criado_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS turmas (
    id uuid PRIMARY KEY,
    professor_sub text NOT NULL REFERENCES usuarios(sub),
    nome text NOT NULL,
    criada_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS matriculas (
    turma_id uuid NOT NULL REFERENCES turmas(id),
    email text NOT NULL,
    estudante_sub text REFERENCES usuarios(sub),
    consentimento_responsavel boolean NOT NULL DEFAULT false,
    criada_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (turma_id, email)
);
CREATE INDEX IF NOT EXISTS matriculas_por_estudante ON matriculas (estudante_sub);
CREATE TABLE IF NOT EXISTS atividades (
    id uuid PRIMARY KEY,
    turma_id uuid NOT NULL REFERENCES turmas(id),
    professor_sub text NOT NULL REFERENCES usuarios(sub),
    titulo text NOT NULL,
    tema text NOT NULL,
    genero text NOT NULL,
    descricao text NOT NULL DEFAULT '',
    orientacoes text NOT NULL DEFAULT '',
    criterios_avaliacao text NOT NULL DEFAULT '',
    prazo timestamptz NOT NULL,
    aceita_apos_prazo boolean NOT NULL DEFAULT true,
    criada_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS producoes (
    id uuid PRIMARY KEY,
    atividade_id uuid NOT NULL REFERENCES atividades(id),
    estudante_sub text NOT NULL REFERENCES usuarios(sub),
    etapa_atual text NOT NULL DEFAULT 'PLANEJAR'
        CHECK (etapa_atual IN ('PLANEJAR','ESCREVER','REVISAR','REESCREVER')),
    status text NOT NULL DEFAULT 'EM_ELABORACAO'
        CHECK (status IN ('EM_ELABORACAO','SUBMETIDA')),
    versao_final integer,
    atrasada boolean NOT NULL DEFAULT false,
    criada_em timestamptz NOT NULL DEFAULT now(),
    submetida_em timestamptz,
    UNIQUE (atividade_id, estudante_sub)
);
CREATE TABLE IF NOT EXISTS versoes (
    producao_id uuid NOT NULL REFERENCES producoes(id),
    numero integer NOT NULL CHECK (numero > 0),
    tipo text NOT NULL CHECK (tipo IN ('AUTOMATICA','MARCADA')),
    etapa text NOT NULL,
    versao_s3 text NOT NULL,
    sha256 text NOT NULL,
    qtd_palavras integer NOT NULL,
    palavras_alteradas integer NOT NULL,
    criada_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (producao_id, numero)
);
CREATE TABLE IF NOT EXISTS transicoes_etapa (
    id uuid PRIMARY KEY,
    producao_id uuid NOT NULL REFERENCES producoes(id),
    de_etapa text NOT NULL,
    para_etapa text NOT NULL,
    versao_numero integer NOT NULL,
    ocorrida_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS colagens (
    id uuid PRIMARY KEY,
    producao_id uuid NOT NULL REFERENCES producoes(id),
    etapa text NOT NULL,
    trecho text NOT NULL,
    qtd_caracteres integer NOT NULL,
    ocorrida_em timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS interacoes (
    id uuid PRIMARY KEY,
    producao_id uuid NOT NULL REFERENCES producoes(id),
    versao_numero integer NOT NULL,
    etapa text NOT NULL,
    status text NOT NULL CHECK (status IN ('PROCESSANDO','CONCLUIDA','INDISPONIVEL')),
    categoria text,
    recusa boolean NOT NULL DEFAULT false,
    bloqueada boolean NOT NULL DEFAULT false,
    criada_em timestamptz NOT NULL DEFAULT now(),
    concluida_em timestamptz
);
CREATE INDEX IF NOT EXISTS versoes_por_producao ON versoes (producao_id, criada_em DESC);
CREATE INDEX IF NOT EXISTS interacoes_por_producao ON interacoes (producao_id, criada_em DESC);
