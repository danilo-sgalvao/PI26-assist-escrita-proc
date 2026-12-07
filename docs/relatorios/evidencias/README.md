# Saídas da análise estática

Coleta realizada em 07/12/2026 sobre as tags anotadas `1.0.0` (commit `59fbb06`) e `v2.0.0` (commit `11020b0`). Nenhum arquivo das tags foi modificado. Os prefixos `/tmp/assist-static/antes` e `/tmp/assist-static/depois` nos JSONs indicam os diretórios temporários dos snapshots.

Versões fixadas: Ruff 0.17.6 (igual à CI) e radon 6.0.1. Comandos executados em cada snapshot:

```bash
ruff check infra --output-format json > ruff-padrao.json
ruff check infra --select C4,PLR,RET,PERF --output-format json > ruff-extra.json
radon cc -s -j infra/lambdas > radon-cc.json
radon raw -j infra/lambdas > radon-raw.json
```

O Ruff retorna status 1 quando encontra avisos; a coleta manteve o JSON mesmo nesses casos. `ruff-padrao.json` representa o gate configurado no projeto, com as exclusões de `infra/ruff.toml`. `ruff-extra.json` amplia as famílias de regras para investigar code smells. O radon `cc` apresenta funções de topo e closures; a média no relatório considera as funções de topo, como na comparação registrada pela equipe. `raw` fornece a contagem SLOC. Para os valores consolidados e a interpretação, consulte [o relatório](../devops-evolucao.md).
