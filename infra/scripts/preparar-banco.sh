#!/usr/bin/env bash
# Aplica as migrações e cria o usuário IAM da aplicação no PostgreSQL da stack de pré-requisitos.
# Executar no AWS CloudShell em ambiente VPC (VPC e sub-rede privada da stack, security group
# GrupoAdministracao), com NatLigado=sim.
# Uso: bash infra/scripts/preparar-banco.sh <pilha-de-pre-requisitos> [banco]
# Sem [banco], usa o banco da saída DatabaseName. Com ele (por exemplo entrelinhas_dev), cria o banco na
# mesma instância se ainda não existir: cada ambiente do implantar.sh usa o seu (T104, #110).
set -euo pipefail

PILHA="${1:?uso: preparar-banco.sh <pilha-de-pre-requisitos> [banco]}"
INFRA="$(cd "$(dirname "$0")/.." && pwd)"

saida() {
  aws cloudformation describe-stacks --stack-name "$PILHA" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

HOST="$(saida DatabaseHost)"
BANCO_BASE="$(saida DatabaseName)"
BANCO="${2:-$BANCO_BASE}"
if ! [[ "$BANCO" =~ ^[a-z][a-z0-9_]{0,62}$ ]]; then echo "Nome de banco inválido: $BANCO" >&2; exit 2; fi
APP="$(saida DatabaseUser)"
SEGREDO="$(saida SegredoMestre)"

if ! command -v psql >/dev/null; then
  sudo dnf install -y -q postgresql17 || sudo dnf install -y -q postgresql16 || sudo dnf install -y -q postgresql15
fi

CREDENCIAIS="$(aws secretsmanager get-secret-value --secret-id "$SEGREDO" --query SecretString --output text)"
export PGUSER="$(printf '%s' "$CREDENCIAIS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["username"])')"
export PGPASSWORD="$(printf '%s' "$CREDENCIAIS" | python3 -c 'import json,sys; print(json.load(sys.stdin)["password"])')"
export PGHOST="$HOST" PGDATABASE="$BANCO_BASE" PGSSLMODE=verify-full PGSSLROOTCERT="$INFRA/lambdas/rds-global-bundle.pem"

if [ "$BANCO" != "$BANCO_BASE" ]; then
  if [ "$(psql -tAc "SELECT 1 FROM pg_database WHERE datname = '$BANCO'")" != 1 ]; then
    echo "Criando o banco $BANCO na mesma instância"
    psql -v ON_ERROR_STOP=1 -q -c "CREATE DATABASE $BANCO"
  fi
  export PGDATABASE="$BANCO"
fi

# Sem tabela de histórico, todas as migrações rodam a cada execução. Até a ferramenta de migração
# da T73 (#79), cada uma precisa poder rodar de novo sem erro (por exemplo, com IF NOT EXISTS).
for migracao in "$INFRA"/migrations/*.sql; do
  echo "Aplicando $(basename "$migracao")"
  psql -v ON_ERROR_STOP=1 -q -f "$migracao"
done

echo "Configurando o usuário da aplicação $APP"
psql -v ON_ERROR_STOP=1 -q -v app="$APP" -f "$INFRA/scripts/usuario-aplicacao.sql"
psql -c '\dp'
