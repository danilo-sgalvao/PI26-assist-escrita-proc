#!/usr/bin/env bash
# Implanta a aplicação num ambiente: gera o change set, confere e só então executa.
# Uso: bash infra/scripts/implantar.sh <dev|hml>
# Opcionais: PILHA_BASE (entrelinhas-base), MODELO (ARN do Bedrock), EMAIL_ALARMES.
set -euo pipefail

AMBIENTE="${1:?uso: implantar.sh <dev|hml>}"
case "$AMBIENTE" in dev|hml) ;; *) echo "Ambiente desconhecido: $AMBIENTE" >&2; exit 2 ;; esac
INFRA="$(cd "$(dirname "$0")/.." && pwd)"
RAIZ="$(dirname "$INFRA")"
PILHA="entrelinhas-$AMBIENTE"
PILHA_BASE="${PILHA_BASE:-entrelinhas-base}"
# O modelo em uso. A escolha definitiva é do ADR-006 (#73), depois da avaliação da T94 (#100).
MODELO="${MODELO:-arn:aws:bedrock:us-east-2::foundation-model/mistral.mistral-large-3-675b-instruct}"
export AWS_DEFAULT_REGION=us-east-2 AWS_REGION=us-east-2 SAM_CLI_TELEMETRY=0
PYTHON="${PYTHON:-python3}"

saida() {
  local valor
  valor="$(aws cloudformation describe-stacks --stack-name "$PILHA_BASE" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text)"
  if [ -z "$valor" ] || [ "$valor" = None ]; then
    echo "A stack $PILHA_BASE não tem a saída $1" >&2
    return 1
  fi
  printf '%s' "$valor"
}

PARAMETROS=()
for nome in DatabaseHost DatabaseName DatabaseUser DatabaseUserArn PrivateSubnets LambdaSecurityGroups; do
  valor="$(saida "$nome")"
  PARAMETROS+=("$nome=$valor")
done
PARAMETROS+=("BedrockModelArn=$MODELO")
if [ -n "${EMAIL_ALARMES:-}" ]; then PARAMETROS+=("EmailAlarmes=$EMAIL_ALARMES"); fi

cd "$RAIZ"
sam build --template-file infra/template.yaml --use-container
REGISTRO="$(mktemp)"
trap 'rm -f "$REGISTRO"' EXIT
sam deploy --config-file "$INFRA/samconfig.toml" --config-env "$AMBIENTE" \
  --no-execute-changeset --parameter-overrides "${PARAMETROS[@]}" | tee "$REGISTRO"

CHANGE_SET="$(grep -oE 'arn:aws:cloudformation:[^[:space:]]+:changeSet/[^[:space:]]+' "$REGISTRO" | tail -n 1 || true)"
if [ -z "$CHANGE_SET" ]; then
  if grep -q 'No changes to deploy' "$REGISTRO"; then
    echo "Nada a mudar em $PILHA."
    exit 0
  fi
  echo "O sam deploy não informou o change set." >&2
  exit 1
fi

# A conferência que o infra/README.md pede: nenhum recurso de dados substituído ou removido.
aws cloudformation describe-change-set --change-set-name "$CHANGE_SET" --output json \
  | "$PYTHON" "$INFRA/scripts/conferir_change_set.py"

SITUACAO="$(aws cloudformation describe-stacks --stack-name "$PILHA" --query 'Stacks[0].StackStatus' --output text)"
aws cloudformation execute-change-set --change-set-name "$CHANGE_SET"
if [ "$SITUACAO" = REVIEW_IN_PROGRESS ]; then
  aws cloudformation wait stack-create-complete --stack-name "$PILHA"
else
  aws cloudformation wait stack-update-complete --stack-name "$PILHA"
fi
echo "$PILHA implantada."
