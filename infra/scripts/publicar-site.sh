#!/usr/bin/env bash
# Gera a SPA com as saídas da stack e publica no bucket. Uso: bash infra/scripts/publicar-site.sh <stack>
set -euo pipefail

PILHA="${1:?uso: publicar-site.sh <stack>}"
RAIZ="$(cd "$(dirname "$0")/../.." && pwd)"
export AWS_DEFAULT_REGION=us-east-2 AWS_REGION=us-east-2

saida() {
  local valor
  valor="$(aws cloudformation describe-stacks --stack-name "$PILHA" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text)"
  if [ -z "$valor" ] || [ "$valor" = None ]; then
    echo "A stack $PILHA não tem a saída $1" >&2
    return 1
  fi
  printf '%s' "$valor"
}

BUCKET="$(saida BucketFrontend)"
VITE_API_URL="$(saida UrlRest)"
VITE_WEBSOCKET_URL="$(saida UrlWebSocket)"
VITE_COGNITO_CLIENT_ID="$(saida CognitoClientId)"
VITE_COGNITO_REGION=us-east-2
export VITE_API_URL VITE_WEBSOCKET_URL VITE_COGNITO_CLIENT_ID VITE_COGNITO_REGION
DISTRIBUICAO="$(aws cloudformation describe-stack-resource --stack-name "$PILHA" --logical-resource-id DistribuicaoFrontend \
  --query StackResourceDetail.PhysicalResourceId --output text)"

cd "$RAIZ/frontend"
npm ci
npm run build

# Sem --delete: um index.html em cache ou uma volta à versão anterior ainda precisa dos arquivos antigos.
# O index.html vai por último, para nunca apontar para arquivo que ainda não chegou.
aws s3 cp dist/assets "s3://$BUCKET/assets" --recursive --exclude "*" --include "*.js" \
  --content-type "text/javascript; charset=utf-8" --cache-control "public, max-age=31536000, immutable"
aws s3 cp dist/assets "s3://$BUCKET/assets" --recursive --exclude "*" --include "*.css" \
  --content-type "text/css; charset=utf-8" --cache-control "public, max-age=31536000, immutable"
aws s3 cp dist/favicon.svg "s3://$BUCKET/favicon.svg" --content-type "image/svg+xml" --cache-control "public, max-age=86400"
aws s3 cp dist/index.html "s3://$BUCKET/index.html" --content-type "text/html; charset=utf-8" --cache-control "no-cache"
aws cloudfront create-invalidation --distribution-id "$DISTRIBUICAO" --paths "/*" > /dev/null
echo "Site publicado em $(saida UrlFrontend)"
