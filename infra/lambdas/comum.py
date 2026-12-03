"""Configuração e acesso PostgreSQL autenticado por IAM."""
import json
import os
from decimal import Decimal

import boto3
import psycopg


def banco():
    host = os.environ["DB_HOST"]
    port = int(os.environ.get("DB_PORT", "5432"))
    user = os.environ["DB_USER"]
    # Padrão de 10 s: na partida a frio dentro da VPC, a primeira conexão com autenticação IAM passou de 5 s (27/11/2026).
    timeout = int(os.environ.get("DB_CONNECT_TIMEOUT", "10"))
    token = boto3.client("rds").generate_db_auth_token(DBHostname=host, Port=port, DBUsername=user)
    return psycopg.connect(host=host, port=port, dbname=os.environ["DB_NAME"], user=user,
                           password=token, sslmode="verify-full",
                           sslrootcert=os.environ["DB_CA_PATH"], connect_timeout=timeout)


def _json_padrao(valor):
    """O DynamoDB devolve todo número como Decimal, que o json não serializa (DEF-004)."""
    if isinstance(valor, Decimal):
        return int(valor) if valor == valor.to_integral_value() else float(valor)
    raise TypeError(f"Tipo não serializável: {type(valor).__name__}")


def resposta(status, data):
    headers = {"Content-Type": "application/json"}
    origin = os.environ.get("FRONTEND_ORIGIN")
    if origin:
        headers.update({"Access-Control-Allow-Origin": origin,
                        "Access-Control-Allow-Headers": "Content-Type,Authorization",
                        "Access-Control-Allow-Methods": "GET,POST,OPTIONS"})
    return {"statusCode": status, "headers": headers,
            "body": json.dumps(data, ensure_ascii=False, default=_json_padrao)}
