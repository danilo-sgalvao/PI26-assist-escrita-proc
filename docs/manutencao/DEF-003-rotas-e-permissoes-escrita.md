# DEF-003 — Rotas da escrita sem autorizador e WebSocket sem permissão no banco

| Campo | Valor |
|---|---|
| Versão | 1.0 |
| Data | 02/12/2026 |
| Autor | Danilo Galvão (com apoio de IA; ver seção 9) |
| Revisor | A definir no PR |
| Estado | Corrigido, em revisão |
| Issue | #150 |
| Categoria (ISO/IEC/IEEE 14764) | **Corretiva**: corrige defeitos introduzidos pelo #149, já integrado na `main` (`653d2a4`) |
| Requisitos afetados | RF01–RF08, RF10–RF14, RF16–RF18, RF20–RF22 (fluxo de escrita e acompanhamento) e RNF08 (aviso por WebSocket) |

## 1. Relato

Na segunda revisão do #149 (escrita processual completa), três defeitos apareceram. Nenhum é pego pela CI, porque os testes do PR injetam as *claims* direto no evento e testam o WebSocket com dublês:

1. **Rotas sem autorizador.** As 23 rotas novas no `infra/template.yaml` não declaram `Auth: {Authorizer: Cognito}`. A API REST não tem autorizador padrão (ele anularia o `security: []` da `GET /saude`), então essas rotas ficam abertas no API Gateway e chegam à Lambda sem `requestContext.authorizer.claims`. O `escrita.usuario()` responde 401 a qualquer pessoa, e o fluxo novo não funciona na AWS.
2. **WebSocket sem permissão.** O novo `infra/scripts/usuario-aplicacao.sql` revoga o `UPDATE` de todas as tabelas e só o devolve em algumas, sem incluir `conexoes`. O `$connect` grava com `INSERT … ON CONFLICT (connection_id) DO UPDATE SET aluno_sub`, e o PostgreSQL exige `UPDATE` na coluna mesmo quando não há conflito. Rodar o `preparar-banco.sh` com esse script quebra o WebSocket de todas as stacks que usam o banco.
3. **Falha sem registro.** O `except Exception` de `escrita.handler` devolve 503 sem registrar nada, então os dois defeitos acima não aparecem no CloudWatch.

## 2. Passos para reproduzir

Testes de regressão desta correção, rodados contra o código da `main` antes dela, com PostgreSQL 16 e o usuário da aplicação configurado como na CI:

```text
python -m unittest infra.tests.test_template \
  infra.tests.test_escrita_integrada.EscritaIntegrada.test_websocket_registra_conexao_com_papel_da_aplicacao_DEF003 \
  infra.tests.test_escrita_integrada.RegistroDeFalha
```

## 3. Resultado esperado

- Toda rota da API REST, exceto `GET /saude`, exige o autorizador Cognito.
- O usuário da aplicação registra e atualiza o dono de uma conexão em `conexoes`, mas não altera outras colunas.
- Uma falha inesperada gera um registro com a rota, o tipo da exceção e o `sqlstate`, sem e-mail, texto do aluno nem mensagem da exceção (RNF01).

## 4. Resultado obtido (antes da correção)

```text
FAIL: test_toda_rota_da_api_rest_exige_cognito_DEF003 (... rota='POST /eu/termo')
AssertionError: None != 'Cognito'
... (23 rotas)
psycopg.errors.InsufficientPrivilege: permission denied for table conexoes
AttributeError: module 'escrita' has no attribute 'log'
FAILED (failures=23, errors=2)
```

## 5. Severidade

**Alta.** O fluxo novo inteiro fica indisponível na AWS, e o aviso por WebSocket para em todas as stacks que compartilham o banco. Não há exposição de dados: a rota sem autorizador responde 401. RN01/RN02 e RN04 não foram afetadas: a saída do modelo continua fechada no catálogo, `versoes` recusa `UPDATE` e `revisoes` recusa `DELETE`.

## 6. Causa raiz

- A convenção "toda rota nova declara o Cognito" (`CLAUDE.md` e comentário do `ApiRest`) não tinha teste. O `sam validate --lint` aceita rota sem autorizador.
- A troca de `GRANT UPDATE ON ALL TABLES` por grants por tabela, feita para reforçar a RN04, não conferiu todos os comandos da aplicação contra o banco real. O único teste com o papel da aplicação cobria as recusas, não os comandos que precisam passar.

## 7. Correção

| Arquivo | Mudança |
|---|---|
| `infra/template.yaml` | `Auth: {Authorizer: Cognito}` nas 23 rotas |
| `infra/scripts/usuario-aplicacao.sql` | `GRANT UPDATE (aluno_sub) ON conexoes` |
| `infra/lambdas/escrita.py` | Registro da falha inesperada com rota, tipo e `sqlstate` |
| `infra/tests/test_template.py` | Novo: toda rota exige Cognito; `/saude` continua aberta e sem autorizador padrão |
| `infra/tests/test_escrita_integrada.py` | Regressões do *upsert* em `conexoes` com o papel da aplicação e do registro sem dados pessoais |
| `.github/workflows/ci.yml` | `pyyaml` explícito para o teste do template |

O quarto achado da revisão, o mesmo e-mail em pools diferentes no banco compartilhado (`usuarios.email` é `UNIQUE`), é tratado na correção da T104 (#110), com um banco por ambiente.

## 8. Verificação

Suíte completa da infra com PostgreSQL 16 e Python 3.12, como na CI: `Ran 31 tests ... OK`; Ruff e Bandit sem achados. A verificação na AWS fica para o próximo deploy: as rotas devem responder 401 sem token e 200 com o ID token, e o `$connect` deve registrar a conexão.

## 9. Uso de IA

Defeitos encontrados, corrigidos e documentados com apoio do Claude Code (Claude Opus 5.5), com revisão de Danilo Galvão.
