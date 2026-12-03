# Monitoramento: disponibilidade e latência da API (Prometheus e Grafana)

| Campo | Valor |
|---|---|
| Versão | 0.2 |
| Data | 02/12/2026 (v0.1: 29/11/2026) |
| Autores | Enzo Machado (v0.1: blackbox, Prometheus e Grafana); Danilo Galvão (v0.2: latência, rota protegida e alvos pela stack), com apoio de IA |
| Estado | Em revisão |
| Tarefa | T106 (#112), parte de Prometheus e Grafana; Implantação e Entrega, item 9 |

## 1. Métricas escolhidas e os Golden Signals

O Google SRE define quatro sinais de ouro: **latência**, **tráfego**, **erros** e **saturação**. Para uma POC com poucos usuários e infraestrutura gerenciada (Lambda, API Gateway), escolhemos os dois que o estudante e o professor sentem primeiro:

| Sinal | Métrica (Prometheus) | Por quê |
|---|---|---|
| **Erros** (disponibilidade) | `probe_success{job="api_saude"}`: 1 se `GET /saude` respondeu 200 | Se a entrada da API cai, ninguém salva o texto (RF04). A média em 5 min é a disponibilidade percebida |
| **Latência** | `probe_duration_seconds` e `probe_http_duration_seconds` por fase (DNS, conexão, TLS, processamento, transferência) | O salvamento automático a cada minuto e o pedido de apoio dependem do tempo de resposta (RNF de desempenho; B10) |
| **Erros** (segurança) | `probe_success{job="api_protegida"}`: 1 se `GET /eu` **sem token** recebeu 401 | Confirma continuamente que o autorizador Cognito está nas rotas. Uma resposta 200 ou 5xx sinaliza a volta do DEF-003 |

**Tráfego** e **saturação** ficam de fora. Na POC, o tráfego é quase zero, e a saturação das Lambdas e do API Gateway é gerenciada pela AWS. Esses dois sinais estão no CloudWatch (T106, #143).

**Limitação.** `/saude` é uma resposta *mock* do API Gateway. Ela mostra que a entrada da API está no ar e quanto tempo ela leva, mas não chega às Lambdas, ao banco nem ao Bedrock. A sonda da rota protegida passa pelo autorizador Cognito, mas também não chega à Lambda.

## 2. Como funciona

```mermaid
flowchart LR
  BB[blackbox exporter] -->|GET /saude e GET /eu, a cada 30 s| API[API Gateway da stack]
  P[Prometheus] -->|/probe| BB
  G[Grafana] -->|PromQL| P
```

- `prometheus.yml`: dois *jobs* (`api_saude` e `api_protegida`), com os alvos lidos de `alvos/*.json` (*file service discovery*).
- `blackbox.yml`: os módulos `http_2xx` e `http_401`.
- `grafana/`: a fonte de dados e o painel **Assistente de Escrita: disponibilidade e latência da API**, provisionados no arranque.

## 3. Como rodar

Na raiz do repositório, com Docker e a AWS CLI autenticada:

```bash
bash monitoring/configurar-alvos.sh entrelinhas-dev     # lê UrlRest da stack e grava monitoring/alvos/*.json
GRAFANA_ADMIN_PASSWORD='<senha local>' docker compose -f monitoring/compose.yaml up -d
```

- Prometheus: `http://localhost:9090/targets`. Os dois alvos devem aparecer `UP`.
- Grafana: `http://localhost:3000` (usuário `admin`). Abra o painel do item anterior.
- Para trocar de ambiente, rode `configurar-alvos.sh` com a outra stack. O Prometheus relê os alvos sem reiniciar.
- Para parar: `docker compose -f monitoring/compose.yaml down`.

Os arquivos de `alvos/` ficam fora do Git, porque têm a URL da API da conta. As portas só abrem em `127.0.0.1`. Não exponha o Prometheus nem o Grafana sem autenticação.

## 4. Limites desta coleta

- A coleta só acontece enquanto o Compose está rodando na máquina de quem monitora. Para ter histórico contínuo, a pilha precisaria rodar de forma persistente na região do projeto (por exemplo, num contêiner no ECS). Isso fica como evolução.
- Com as stacks desligadas, as sondas falham. Isso é o esperado, e o painel mostra.

## 5. Uso de IA

v0.1 com apoio do Codex; v0.2 com apoio do Claude Code (Claude Opus 5.5), revisada por Danilo Galvão.
