#!/usr/bin/env bash
# Gera os alvos do Prometheus a partir da saída UrlRest de uma stack. Uso: bash monitoring/configurar-alvos.sh <stack>
# Os arquivos ficam fora do Git (.gitignore): a URL da API é da conta, e o repositório é público.
set -euo pipefail

PILHA="${1:?uso: configurar-alvos.sh <stack, por exemplo entrelinhas-dev>}"
PASTA="$(cd "$(dirname "$0")" && pwd)/alvos"
export AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-us-east-2}"

# A AWS CLI do Windows termina as linhas com \r\n.
URL="$(aws cloudformation describe-stacks --stack-name "$PILHA" \
  --query "Stacks[0].Outputs[?OutputKey=='UrlRest'].OutputValue" --output text | tr -d '\r')"
if [ -z "$URL" ] || [ "$URL" = None ]; then
  echo "A stack $PILHA não tem a saída UrlRest" >&2
  exit 1
fi
URL="${URL%/}"

mkdir -p "$PASTA"
for alvo in "saude:$URL/saude" "protegida:$URL/eu"; do
  printf '[{"targets": ["%s"], "labels": {"stack": "%s"}}]\n' "${alvo#*:}" "$PILHA" > "$PASTA/${alvo%%:*}.json"
done
echo "Alvos de $PILHA gravados em $PASTA"
