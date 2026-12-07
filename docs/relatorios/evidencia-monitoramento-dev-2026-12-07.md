# Evidência de coleta do monitoramento — dev

Data (UTC): 2026-12-07T22:13:22+00:00.
Origem: cópia isolada de `origin/main:monitoring/`, apontada para a API pública configurada no frontend dev. Nenhuma conta de teste foi usada.

| Alvo | Estado no Prometheus | `probe_success` |
|---|---|---:|
| `api_protegida` | `up` | 1 |
| `api_saude` | `up` | 1 |

- `probe_duration_seconds{job="api_saude"}`: 0.44581007 s na última amostra.
- Disponibilidade média de `/saude` nos últimos cinco minutos: 100%.
- Grafana 12.1.0 respondeu à API de saúde e listou o dashboard provisionado `assistente-saude` ("Assistente de Escrita: disponibilidade e latência da API").

Esta evidência confirma a coleta naquele instante; não demonstra disponibilidade contínua. As capturas da [tela de alvos do Prometheus](evidencias/prometheus-targets-dev-2026-12-07.png) e do [dashboard Grafana](evidencias/grafana-dashboard-dev-2026-12-07.png) foram realizadas em 07/12/2026 e incluídas no relatório final.
