# Modelo de dados implementado e dicionário de dados

| Campo | Valor |
|---|---|
| Versão | 1.0 |
| Data | 02/12/2026 |
| Autor | Danilo Galvão, com apoio de IA (Claude Code, Claude Opus 5.5) |
| Revisor | A definir no PR |
| Estado | Em revisão |
| Tarefa | T75 (#81) |
| Conformidade | Persistência de Dados: P01, P02 e T-P03 |
| Fonte | `infra/migrations/001_inicial.sql`, `002_escrita_processual.sql` e `003_refatoracao_etapas_e_versoes.sql`; `infra/scripts/usuario-aplicacao.sql`; `infra/template.yaml` |

Este documento descreve **o que está implementado** na `main`. O modelo conceitual e as decisões de design estão em `docs/arquitetura/modelo-de-dados-e-api.md`. A divisão entre PostgreSQL, S3 e DynamoDB e o motivo dela estão em `docs/dados/arquitetura-de-dados.md` e no ADR-011.

## 1. Modelo ER do PostgreSQL

Identificadores são `uuid`, datas são `timestamptz`, e a pessoa é identificada pelo `sub` do Cognito. O diagrama mostra só as chaves. As colunas estão no dicionário (seção 3).

```mermaid
erDiagram
  USUARIOS ||--o{ TURMAS : "leciona"
  USUARIOS ||--o{ ATIVIDADES : "cria"
  TURMAS ||--o{ MATRICULAS : "tem"
  USUARIOS |o--o{ MATRICULAS : "estudante (após o 1º acesso)"
  TURMAS ||--o{ ATIVIDADES : "recebe"
  ATIVIDADES ||--o{ PRODUCOES : "origina"
  USUARIOS ||--o{ PRODUCOES : "elabora"
  PRODUCOES ||--o{ VERSOES : "registra"
  PRODUCOES ||--o{ TRANSICOES_ETAPA : "muda de etapa"
  VERSOES ||--o{ TRANSICOES_ETAPA : "marcada na transição"
  PRODUCOES ||--o{ COLAGENS : "registra"
  PRODUCOES ||--o{ INTERACOES : "pede apoio"
  VERSOES ||--o{ INTERACOES : "lida pelo assistente"
  ETAPAS ||--o{ PRODUCOES : "etapa atual"
  ETAPAS ||--o{ VERSOES : "etapa"
  ETAPAS ||--o{ TRANSICOES_ETAPA : "de / para"
  ETAPAS ||--o{ COLAGENS : "etapa"
  ETAPAS ||--o{ INTERACOES : "etapa"

  USUARIOS {
    text sub PK
  }
  TURMAS {
    uuid id PK
  }
  MATRICULAS {
    uuid turma_id PK, FK
    text email PK
  }
  ATIVIDADES {
    uuid id PK
  }
  PRODUCOES {
    uuid id PK
  }
  VERSOES {
    uuid producao_id PK, FK
    integer numero PK
  }
  TRANSICOES_ETAPA {
    uuid id PK
  }
  COLAGENS {
    uuid id PK
  }
  INTERACOES {
    uuid id PK
  }
  ETAPAS {
    text codigo PK
  }
  REVISOES {
    uuid id PK
  }
  CONEXOES {
    text connection_id PK
  }
```

`REVISOES` e `CONEXOES` não se ligam às outras tabelas:
- `revisoes` é o índice do fluxo inicial, mantido por compatibilidade (*Parallel Change*, ver `migracoes-e-rollback.md`, seção 3);
- `conexoes` guarda as conexões WebSocket abertas, ligadas à pessoa pelo `aluno_sub`.

## 2. Regras que o banco garante

| Regra | Como |
|---|---|
| Uma produção por estudante e atividade | `UNIQUE (atividade_id, estudante_sub)` em `producoes` |
| Versões numeradas e sem repetição | PK `(producao_id, numero)` e `CHECK (numero > 0)` em `versoes` |
| Etapa sempre entre as quatro da ERS (RF17) | FK para `etapas` nas seis colunas de etapa (`003`) |
| Transição e interação citam versão existente | FK `(producao_id, versao_numero)` → `versoes` (`003`) |
| Valores fechados | `CHECK` em `perfil`, `status`, `tipo` e `revisoes.status` |
| **Histórico imutável (RN04)** | O usuário da aplicação só tem `SELECT` e `INSERT` em `versoes`, `transicoes_etapa` e `colagens`; não tem `DELETE` em `revisoes`; em `interacoes`, só pode alterar as colunas de resultado; em `etapas`, só lê. Testado em `test_escrita_integrada.py` e `test_migracoes.py` |

## 3. Dicionário de dados

Coluna **Pessoal** (LGPD, RNF01):
- **sim**: identifica a pessoa diretamente;
- **pseudônimo**: o `sub` do Cognito, que só identifica a pessoa com o pool;
- **conteúdo**: texto escrito pela pessoa, que pode conter dados pessoais;
- **não**: nenhum dos casos acima.

### 3.1 `usuarios` (002): pessoa que já acessou o sistema

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `sub` | text | PK | Identificador do usuário no Cognito | pseudônimo |
| `email` | text | NOT NULL, UNIQUE | E-mail do token; liga a matrícula à pessoa | sim |
| `nome` | text | NOT NULL | Nome do token ou parte local do e-mail | sim |
| `perfil` | text | NOT NULL, CHECK (`ESTUDANTE`, `PROFESSOR`) | Vem do grupo do Cognito a cada acesso | não |
| `termo_aceito_em` | timestamptz | | Aceite do termo de ciência (RF21) | não |
| `criado_em` | timestamptz | NOT NULL, padrão `now()` | Primeiro acesso | não |

### 3.2 `turmas` (002)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador da turma | não |
| `professor_sub` | text | NOT NULL, FK → `usuarios.sub` | Professor responsável | pseudônimo |
| `nome` | text | NOT NULL | Nome dado pelo professor | não |
| `criada_em` | timestamptz | NOT NULL, padrão `now()` | Criação | não |

### 3.3 `matriculas` (002)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `turma_id` | uuid | PK, FK → `turmas.id` | Turma | não |
| `email` | text | PK | E-mail informado pelo professor, antes de o estudante acessar | sim |
| `estudante_sub` | text | FK → `usuarios.sub`, índice | Preenchido no primeiro acesso do estudante com esse e-mail | pseudônimo |
| `consentimento_responsavel` | boolean | NOT NULL, padrão `false` | Professor confirmou o consentimento do responsável; sem ele, o estudante não vê as atividades | não |
| `criada_em` | timestamptz | NOT NULL, padrão `now()` | Matrícula | não |

### 3.4 `atividades` (002)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador da atividade | não |
| `turma_id` | uuid | NOT NULL, FK → `turmas.id` | Turma que recebe | não |
| `professor_sub` | text | NOT NULL, FK → `usuarios.sub` | Autor da atividade | pseudônimo |
| `titulo`, `tema` | text | NOT NULL | Enunciado | não |
| `genero` | text | NOT NULL | Gênero textual; a lista fechada fica no código (`GENEROS`) | não |
| `descricao`, `orientacoes`, `criterios_avaliacao` | text | NOT NULL, padrão `''` | Textos do professor; `orientacoes` vai ao modelo como contexto | não |
| `prazo` | timestamptz | NOT NULL | Prazo da entrega | não |
| `aceita_apos_prazo` | boolean | NOT NULL, padrão `true` | Se aceita submissão atrasada, marcada como tal (B4) | não |
| `criada_em` | timestamptz | NOT NULL, padrão `now()` | Criação | não |

### 3.5 `producoes` (002)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador da produção; também a chave no S3 e no DynamoDB | não |
| `atividade_id` | uuid | NOT NULL, FK → `atividades.id`; UNIQUE com `estudante_sub` | Atividade | não |
| `estudante_sub` | text | NOT NULL, FK → `usuarios.sub` | Autor | pseudônimo |
| `etapa_atual` | text | NOT NULL, padrão `PLANEJAR`, CHECK e FK → `etapas` | Etapa em que o estudante está | não |
| `status` | text | NOT NULL, CHECK (`EM_ELABORACAO`, `SUBMETIDA`) | Situação | não |
| `versao_final` | integer | | Número da versão submetida | não |
| `atrasada` | boolean | NOT NULL, padrão `false` | Submetida depois do prazo | não |
| `criada_em`, `submetida_em` | timestamptz | `criada_em` NOT NULL | Início e submissão | não |

### 3.6 `versoes` (002, append-only)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `producao_id` | uuid | PK, FK → `producoes.id` | Produção | não |
| `numero` | integer | PK, CHECK (> 0) | Número sequencial da versão | não |
| `tipo` | text | NOT NULL, CHECK (`AUTOMATICA`, `MARCADA`) | Salvamento automático ou versão marcada (troca de etapa, submissão) | não |
| `etapa` | text | NOT NULL, FK → `etapas` | Etapa em que foi salva | não |
| `versao_s3` | text | NOT NULL | `VersionId` do objeto `producoes/{id}/conteudo.json`: aponta o conteúdo exato | não |
| `sha256` | text | NOT NULL | Hash do conteúdo; evita versão automática repetida | não |
| `qtd_palavras` | integer | NOT NULL | Palavras do texto | não |
| `palavras_alteradas` | integer | NOT NULL | Diferença em relação à versão anterior (indicadores) | não |
| `criada_em` | timestamptz | NOT NULL, padrão `now()`, índice com `producao_id` | Momento do salvamento | não |

### 3.7 `transicoes_etapa` (002, append-only)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador | não |
| `producao_id` | uuid | NOT NULL, FK → `producoes.id` | Produção | não |
| `de_etapa`, `para_etapa` | text | NOT NULL, FK → `etapas` | Origem e destino (uma etapa por vez) | não |
| `versao_numero` | integer | NOT NULL, FK `(producao_id, versao_numero)` → `versoes` | Versão marcada na transição | não |
| `ocorrida_em` | timestamptz | NOT NULL, padrão `now()` | Momento; usado no tempo por etapa | não |

### 3.8 `colagens` (002, append-only)

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador | não |
| `producao_id` | uuid | NOT NULL, FK → `producoes.id` | Produção | não |
| `etapa` | text | NOT NULL, FK → `etapas` | Etapa em que colou | não |
| `trecho` | text | NOT NULL | Texto colado no editor (apoio à avaliação, sem veredito, RN06) | conteúdo |
| `qtd_caracteres` | integer | NOT NULL | Tamanho do trecho | não |
| `ocorrida_em` | timestamptz | NOT NULL, padrão `now()` | Momento | não |

### 3.9 `interacoes` (002): índice dos pedidos de apoio

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador do pedido; também a chave no S3 e no DynamoDB | não |
| `producao_id` | uuid | NOT NULL, FK → `producoes.id` | Produção | não |
| `versao_numero` | integer | NOT NULL, FK `(producao_id, versao_numero)` → `versoes` | Versão que o assistente leu | não |
| `etapa` | text | NOT NULL, FK → `etapas` | Etapa do pedido | não |
| `status` | text | NOT NULL, CHECK (`PROCESSANDO`, `CONCLUIDA`, `INDISPONIVEL`) | Situação; vira `INDISPONIVEL` depois de 30 min sem resposta | não |
| `categoria` | text | | Categoria do primeiro item do catálogo, ou `PEDIDO_DE_ESCRITA` na recusa | não |
| `recusa` | boolean | NOT NULL, padrão `false` | Pedido para a IA escrever, recusado (RN01) | não |
| `bloqueada` | boolean | NOT NULL, padrão `false` | Resposta fora do formato, trocada pela orientação de reserva (FA02) | não |
| `criada_em`, `concluida_em` | timestamptz | `criada_em` NOT NULL | Pedido e resposta | não |

### 3.10 `etapas` (003): tabela de referência

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `codigo` | text | PK | `PLANEJAR`, `ESCREVER`, `REVISAR`, `REESCREVER` | não |
| `ordem` | smallint | NOT NULL, UNIQUE, CHECK (1 a 4) | Ordem no processo | não |
| `nome` | text | NOT NULL | Nome exibível | não |

### 3.11 `revisoes` (001): fluxo inicial, mantido por compatibilidade

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `id` | uuid | PK | Identificador do envio | não |
| `aluno_sub` | text | NOT NULL | Autor | pseudônimo |
| `chave_s3` | text | NOT NULL, UNIQUE | `redacoes/{id}.txt` | não |
| `status` | text | NOT NULL, CHECK (`PROCESSANDO`, `CONCLUIDO`) | Situação | não |
| `criada_em` | timestamptz | NOT NULL, padrão `now()` | Envio | não |

### 3.12 `conexoes` (001): conexões WebSocket abertas

| Coluna | Tipo | Restrições | Significado | Pessoal |
|---|---|---|---|---|
| `connection_id` | text | PK | Identificador da conexão no API Gateway | não |
| `aluno_sub` | text | NOT NULL, índice | Dono da conexão; recebe os avisos | pseudônimo |
| `criada_em` | timestamptz | NOT NULL, padrão `now()` | Abertura | não |

## 4. Dados fora do PostgreSQL

### 4.1 S3 (bucket de redações, versionado e criptografado)

| Chave | Formato | Conteúdo | Pessoal |
|---|---|---|---|
| `producoes/{id_producao}/conteudo.json` | JSON UTF-8 | `{"planejamento", "texto"}`; cada salvamento é uma versão do objeto, apontada por `versoes.versao_s3` | conteúdo |
| `pedidos/{id_producao}/{id_interacao}.json` | JSON UTF-8 | `mensagem`, `trecho_selecionado`, `versao_numero`, `versao_s3`; único prefixo do fluxo novo que dispara o processamento | conteúdo |
| `redacoes/{id}.txt` | texto UTF-8 | Fluxo inicial | conteúdo |

Nenhuma chave contém nome, e-mail ou `sub`.

### 4.2 DynamoDB

| Tabela | Chave | Atributos | Pessoal |
|---|---|---|---|
| `Interacoes` | `id_producao` (HASH) + `id_interacao` (RANGE) | `versao_numero`, `etapa`, `mensagem`, `trecho_selecionado`, `categoria`, `recusa`, `bloqueada`, `orientacoes` (lista com `codigo`, `tipo`, `texto`, `inicio`, `fim`), `modelo`, `versao_catalogo` | conteúdo (`mensagem`, `trecho_selecionado`) |
| `Sugestoes` | `id_producao` (HASH) | `versao_s3`, `sugestoes` (fluxo inicial) | não |

As duas tabelas têm PITR, criptografia e gravação condicional (`attribute_not_exists`), e nenhuma regra apaga itens.

### 4.3 Navegador

O frontend não guarda mais o histórico no `sessionStorage`: as versões vêm do servidor (`GET /producoes/{id}/versoes`). A sessão do Cognito (tokens) fica em memória enquanto a aba está aberta.

## 5. Uso de IA

Levantamento feito a partir das migrações e do código com apoio do Claude Code (Claude Opus 5.5) e revisado por Danilo Galvão.
