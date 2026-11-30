# Disponibilidade da API

A métrica `probe_success` acompanha a **disponibilidade**, um dos quatro Golden Signals do Google. O blackbox exporter chama `GET /v1/saude` a cada 30 segundos; o Prometheus coleta o resultado e o Grafana mostra a média dos últimos cinco minutos e a série temporal.

1. Quando a stack voltar a funcionar, obtenha a saída `UrlRest` da stack em `us-east-2`. Ela já termina em `/v1`; substitua o alvo em `prometheus.yml` por `UrlRest` + `/saude`, sem repetir `/v1`.
2. Defina `GRAFANA_ADMIN_PASSWORD` no ambiente e execute `docker compose -f monitoring/compose.yaml up -d` na raiz do repositório.
3. Acesse `http://localhost:3000` e abra **Assistente de Escrita: disponibilidade da API**. Em `http://localhost:9090/targets`, confirme que o alvo está `UP`.

**Estado (T106, #112):** conforme a revisão de 30/11/2026, as stacks estão desligadas desde 29/11. A configuração local e o dashboard podem ser verificados agora; a coleta de dados reais e a evidência de `/targets` em `UP` dependem de religar a stack e manter o monitoramento em execução.

O endpoint `/saude` é uma resposta mock do API Gateway; portanto, esta métrica comprova alcance do gateway, mas não a saúde das Lambdas, do banco ou do Bedrock. A coleta local para quando o Compose para. Para histórico contínuo, hospede a stack de monitoramento de forma persistente na Região selecionada do projeto. Não exponha as portas do Prometheus ou Grafana publicamente sem autenticação.
