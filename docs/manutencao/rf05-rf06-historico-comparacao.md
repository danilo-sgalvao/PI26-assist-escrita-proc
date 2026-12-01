# Incremento RF05/RF06 — histórico e comparação de versões

| Campo | Valor |
|---|---|
| Versão | 0.1 |
| Data | 01/12/2026 |
| Autor | Enzo, com apoio de IA (OpenAI Codex) |
| Revisor | Pendente |
| Estado | Implementado localmente; pendente de revisão do PR |

## Design

O componente `HistoricoProcesso` é usado pelo estudante e pelo professor. Recebe a lista de versões já autorizada pela API; os filtros por etapa e tipo atuam nessa lista sem alterar a seleção de comparação. Assim, é possível comparar qualquer par de versões, inclusive automáticas, mesmo quando a lista visível está filtrada. A comparação continua sendo calculada pelo endpoint `GET /producoes/{id}/comparacao`.

Quando há versões marcadas, o par sugerido começa na primeira marcada e termina na versão submetida ou na última marcada disponível. Cada seletor pode ser alterado livremente. A comparação é desabilitada para números iguais ou quando há menos de duas versões. O resultado anterior deixa de aparecer quando a seleção muda.

O professor carrega as versões da produção escolhida pelo endpoint `GET /producoes/{id}/versoes`. Ao trocar de atividade ou estudante, o detalhe anterior é ocultado enquanto os novos dados são carregados. O componente conserva a abertura de uma versão indicada pelo assistente, com destaque do trecho correspondente.

## Testes e evidências

- Filtro combinado por etapa e tipo, mantendo todas as versões nos seletores de comparação.
- Comparação entre duas versões automáticas e par padrão primeira marcada × final.
- Abertura de trecho citado pelo assistente e consulta do histórico pelo professor.
- `npm run lint`, `npm test` (17 testes) e `npm run build` passaram com Node 22.

## Limites

Os filtros são aplicados no cliente sobre a lista de versões da produção; o endpoint já permite filtros por etapa e tipo. Não houve mudança no contrato da API nem nos dados gravados. A autorização para estudante e professor permanece na API. O fluxo depende da implantação do PR de escrita processual.

## Uso de IA

OpenAI Codex auxiliou no componente, na integração, nos testes e neste documento. Os resultados foram verificados por lint, testes e build; a revisão humana do PR continua pendente.
