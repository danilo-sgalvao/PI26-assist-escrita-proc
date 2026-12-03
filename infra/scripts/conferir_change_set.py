"""Recusa o change set que substitui ou remove recurso com dados (T104 e T105).

Lê da entrada padrão o JSON de "aws cloudformation describe-change-set". Sai com 1 se houver risco.
"""
import json
import sys

# Recursos que guardam dados: perdê-los apaga texto do aluno (RN04), resultados ou contas.
TIPOS_COM_DADOS = {
    "AWS::S3::Bucket",
    "AWS::DynamoDB::Table",
    "AWS::Cognito::UserPool",
    "AWS::Cognito::UserPoolClient",
    "AWS::RDS::DBInstance",
    "AWS::RDS::DBCluster",
    # A DLQ guarda as mensagens que o runbook manda reprocessar; os grupos de log são evidência de operação.
    "AWS::SQS::Queue",
    "AWS::Logs::LogGroup",
}


def problemas(change_set):
    """Lista o que impede a execução. "Conditional" também impede: só se sabe na hora de executar."""
    encontrados = []
    for item in change_set.get("Changes", []):
        mudanca = item.get("ResourceChange") or {}
        if mudanca.get("ResourceType") not in TIPOS_COM_DADOS:
            continue
        nome = f"{mudanca.get('LogicalResourceId')} ({mudanca['ResourceType']})"
        if mudanca.get("Action") in ("Remove", "Dynamic"):
            encontrados.append(f"{nome}: ação {mudanca['Action']}")
        elif mudanca.get("Action") == "Modify" and mudanca.get("Replacement") in ("True", "Conditional"):
            encontrados.append(f"{nome}: substituição {mudanca['Replacement']}")
    return encontrados


def main(entrada=sys.stdin):
    change_set = json.load(entrada)
    if change_set.get("Status") != "CREATE_COMPLETE" or change_set.get("NextToken"):
        print("Change set incompleto: não dá para conferir.", file=sys.stderr)
        return 1
    encontrados = problemas(change_set)
    for problema in encontrados:
        print(f"BLOQUEADO {problema}", file=sys.stderr)
    if encontrados:
        print("Nada foi executado. Revise o change set à mão (infra/README.md).", file=sys.stderr)
        return 1
    print(f"Change set conferido: {len(change_set.get('Changes', []))} mudança(s), nenhuma em recurso de dados com risco.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
