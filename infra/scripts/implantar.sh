#!/usr/bin/env bash
# Implanta a aplicação num ambiente: gera o change set, confere e só então executa.
# Uso: bash infra/scripts/implantar.sh <dev|hml>
# Opcionais: PILHA_BASE (entrelinhas-base), BANCO (entrelinhas_<ambiente>), MODELO (ARN do Bedrock),
# EMAIL_ALARMES (exige o parâmetro EmailAlarmes, que entra no template com a T106, #112), PAPEL_EXECUCAO (ARN),
# SAM e PYTHON.
# Roda no Linux, no WSL, no CloudShell e no Git Bash do Windows (AWS CLI com \r\n, SAM CLI como sam.cmd).
set -euo pipefail

AMBIENTE="${1:?uso: implantar.sh <dev|hml>}"
case "$AMBIENTE" in dev|hml) ;; *) echo "Ambiente desconhecido: $AMBIENTE" >&2; exit 2 ;; esac
INFRA="$(cd "$(dirname "$0")/.." && pwd)"
RAIZ="$(dirname "$INFRA")"
PILHA="entrelinhas-$AMBIENTE"
PILHA_BASE="${PILHA_BASE:-entrelinhas-base}"
# O modelo em uso. A escolha definitiva é do ADR-006 (#73), depois da avaliação da T94 (#100).
MODELO="${MODELO:-arn:aws:bedrock:us-east-2::foundation-model/mistral.mistral-large-3-675b-instruct}"
# Cada ambiente tem o próprio banco na instância da entrelinhas-base: o mesmo e-mail em dois pools do
# Cognito não colide em usuarios.email, e uma migração em dev não muda o esquema de hml. Sem custo extra.
BANCO="${BANCO:-entrelinhas_$AMBIENTE}"
if ! [[ "$BANCO" =~ ^[a-z][a-z0-9_]{0,62}$ ]]; then echo "Nome de banco inválido: $BANCO" >&2; exit 2; fi
export AWS_DEFAULT_REGION=us-east-2 AWS_REGION=us-east-2 SAM_CLI_TELEMETRY=0

# No Windows, python3 pode ser o atalho da Microsoft Store, que não executa nada: testa antes de usar.
if [ -z "${PYTHON:-}" ]; then
  for candidato in python3 python py; do
    if "$candidato" -c 'import json' >/dev/null 2>&1; then PYTHON="$candidato"; break; fi
  done
fi
: "${PYTHON:?Python não encontrado; defina PYTHON}"
# O SAM CLI do Windows é instalado como sam.cmd, que o Git Bash não acha pelo nome sam.
if [ -z "${SAM:-}" ]; then
  if command -v sam >/dev/null 2>&1; then SAM=sam; else SAM=sam.cmd; fi
fi

# A AWS CLI do Windows termina as linhas com \r\n, e o $(...) só tira o \n.
aws_texto() {
  aws "$@" --output text | tr -d '\r'
}

saida() {
  local valor
  valor="$(aws_texto cloudformation describe-stacks --stack-name "$PILHA_BASE" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue")"
  if [ -z "$valor" ] || [ "$valor" = None ]; then
    echo "A stack $PILHA_BASE não tem a saída $1" >&2
    return 1
  fi
  printf '%s' "$valor"
}

PARAMETROS=()
for nome in DatabaseHost DatabaseUser DatabaseUserArn PrivateSubnets LambdaSecurityGroups; do
  valor="$(saida "$nome")"
  PARAMETROS+=("$nome=$valor")
done
PARAMETROS+=("DatabaseName=$BANCO" "BedrockModelArn=$MODELO")
if [ -n "${EMAIL_ALARMES:-}" ]; then PARAMETROS+=("EmailAlarmes=$EMAIL_ALARMES"); fi

EXTRAS=()
if [ -n "${PAPEL_EXECUCAO:-}" ]; then EXTRAS+=(--role-arn "$PAPEL_EXECUCAO"); fi

cd "$RAIZ"
"$SAM" build --template-file infra/template.yaml --use-container
REGISTRO="$(mktemp)"
trap 'rm -f "$REGISTRO"' EXIT
"$SAM" deploy --config-file "$INFRA/samconfig.toml" --config-env "$AMBIENTE" \
  --no-execute-changeset ${EXTRAS[@]+"${EXTRAS[@]}"} --parameter-overrides "${PARAMETROS[@]}" | tee "$REGISTRO"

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

SITUACAO="$(aws_texto cloudformation describe-stacks --stack-name "$PILHA" --query 'Stacks[0].StackStatus')"
aws cloudformation execute-change-set --change-set-name "$CHANGE_SET"
if [ "$SITUACAO" = REVIEW_IN_PROGRESS ]; then
  aws cloudformation wait stack-create-complete --stack-name "$PILHA"
else
  aws cloudformation wait stack-update-complete --stack-name "$PILHA"
fi
echo "$PILHA implantada."
