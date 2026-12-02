# Refatoração do editor — T87

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 01/12/2026 |
| Autor | Enzo Machado, com apoio de IA (Codex) |
| Revisor | Pendente |
| Estado | Proposta para revisão |

## Contexto e técnica

A T87 (#93) pede a separação do editor antes de acrescentar etapas, salvamento automático e histórico do servidor. Na `main` de base (`5015563`), `Escrita.tsx` reunia login, editor, painel de revisão, histórico e efeitos de comunicação com a API em um único módulo de 12.667 bytes.

Aplicou-se **Extract Component**: `Editor`, `PainelRevisao` e `HistoricoVersoes` recebem dados e ações por propriedades. O estado e os efeitos continuam em `Workspace`; o tipo `Versao` e o rótulo de status ficaram em `components/versoes.ts`. Depois da extração, `Escrita.tsx` tem 9.281 bytes, redução de 3.386 bytes (26,7%). Cada painel tem seu próprio módulo e os três foram formatados para leitura.

## Comportamento preservado

A tela ainda envia cada texto para `POST /producoes`, mantém o histórico da sessão em `sessionStorage`, consulta a revisão e exibe as orientações. Nenhum endpoint, esquema, permissão ou texto enviado ao Bedrock mudou. O salvamento automático e as versões por produção dependem das APIs e da migração das T74, T82 e T83; este PR não declara essas funcionalidades como prontas.

## Verificação

No Node 22: ESLint sem erros, 11 testes frontend aprovados e build Vite concluído. Os testes existentes cobrem login, ciência antes do envio, revisão recebida e preservação do texto quando o envio falha.

## Uso de IA

Codex auxiliou na extração e formatação dos componentes e na redação deste registro. A equipe deve revisar o diff e a integração antes do merge.
