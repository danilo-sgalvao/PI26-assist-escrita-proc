# Registro de mudanças

Segue o [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/). Cada PR que muda o comportamento acrescenta uma linha em "Não lançado". Mudanças de manutenção citam a categoria da ISO/IEC/IEEE 14764 e o registro (DEF ou MUD).

**Numeração:** o padrão das tags novas (`v<versão>`) e a relação com a tag `1.0.0` são decisão da equipe na T109 (#115). O plano v1.2 (Tabela 90) previa v0.1.0 a v1.0.0, com a v1.0.0 na entrega.

## [Não lançado]

### Adicionado

- Prévia da fatia 3: orientações de um catálogo, por trecho do texto, com conferência determinística da resposta do modelo (#98, PR #136).
- Template dos pré-requisitos (rede e PostgreSQL) e registro de implantação (PR #136).
- Processo de manutenção, modelos de issue e de PR e CODEOWNERS (#74, PR #132).
- Logs em JSON com o identificador da produção, rastreamento, alarmes e painel (#112).
- Versões e alias das Lambdas, com volta automática se um alarme disparar durante a troca (#115).

### Corrigido

- **DEF-001** (manutenção corretiva): o health check do frontend consultava `/api/health`, rota que não existe, e passou a usar `/saude` (#117, PR #133).
- Chamada ao Bedrock com *tool use* forçado, e rotas da API que não eram criadas (achados no primeiro deploy, PR #136).

## [1.0.0] - 2026-11-29

Tag sobre o commit `59fbb06` da `main`, anterior à evolução DevOps.

### Adicionado

- Arquitetura serverless na AWS (SAM, cinco Lambdas em Python) com o fluxo assíncrono de revisão e as telas de escrita e de termo.
- Design do modelo de dados e da API, com as decisões D1 a D5 (#13, PR #67).
- CI com testes, lint, análise estática e cobertura (#75, PR #134).

[Não lançado]: https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/compare/1.0.0...main
[1.0.0]: https://github.com/danilo-sgalvao/PI26-assist-escrita-proc/tree/1.0.0
