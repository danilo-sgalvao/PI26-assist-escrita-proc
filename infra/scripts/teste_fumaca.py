"""Smoke test do ambiente implantado (T105): usuários e redação sintéticos, do POST à recusa a outro aluno.

Uso: python infra/scripts/teste_fumaca.py <stack>
Não imprime senha, token nem texto. Os usuários são apagados no fim; a redação sintética fica (RN04).
"""
import json
import secrets
import string
import sys
import time
import urllib.error
import urllib.request
import uuid

import boto3

REGIAO = "us-east-2"
# Redação inventada, em um parágrafo só: o processador deve sempre devolver ao menos uma orientação.
REDACAO = "Este é um texto sintético de verificação do ambiente. Ele não foi escrito por nenhum estudante."


class Falha(Exception):
    """Verificação que não passou; a mensagem é segura para o log."""


def conferir(condicao, mensagem):
    if not condicao:
        raise Falha(mensagem)
    print(f"ok: {mensagem}")


def chamar(metodo, url, token=None, corpo=None):
    """Devolve (status, corpo em JSON ou None)."""
    cabecalhos = {"Content-Type": "application/json"}
    if token:
        cabecalhos["Authorization"] = token
    dados = json.dumps(corpo).encode("utf-8") if corpo is not None else None
    pedido = urllib.request.Request(url, data=dados, headers=cabecalhos, method=metodo)
    try:
        with urllib.request.urlopen(pedido, timeout=35) as resposta:
            status, bruto = resposta.status, resposta.read()
    except urllib.error.HTTPError as erro:
        status, bruto = erro.code, erro.read()
    try:
        return status, json.loads(bruto)
    except ValueError:
        return status, None


def senha_aleatoria():
    alfabeto = string.ascii_letters + string.digits
    # O sufixo garante as quatro classes de caractere da política padrão do Cognito.
    return "".join(secrets.choice(alfabeto) for _ in range(24)) + "aA1!"


def criar_usuario(cognito, pool, cliente, criados):
    email = f"fumaca-{uuid.uuid4()}@example.com"
    senha = senha_aleatoria()
    cognito.admin_create_user(UserPoolId=pool, Username=email, MessageAction="SUPPRESS",
                              UserAttributes=[{"Name": "email", "Value": email}, {"Name": "email_verified", "Value": "true"}])
    criados.append(email)
    cognito.admin_set_user_password(UserPoolId=pool, Username=email, Password=senha, Permanent=True)
    sessao = cognito.initiate_auth(ClientId=cliente, AuthFlow="USER_PASSWORD_AUTH",
                                   AuthParameters={"USERNAME": email, "PASSWORD": senha})
    return sessao["AuthenticationResult"]["IdToken"]


def verificar(saidas, cognito, http=chamar, dormir=time.sleep, tentativas=24):
    api = saidas["UrlRest"]
    criados = []
    try:
        status, _ = http("GET", f"{api}/saude")
        conferir(status == 200, "GET /saude responde 200")
        corpo = {"texto": REDACAO, "consentimento": True}
        status, _ = http("POST", f"{api}/producoes", corpo=corpo)
        conferir(status == 401, "POST sem token é recusado")

        pool, cliente = saidas["CognitoUserPoolId"], saidas["CognitoClientId"]
        dono = criar_usuario(cognito, pool, cliente, criados)
        outro = criar_usuario(cognito, pool, cliente, criados)
        status, dados = http("POST", f"{api}/producoes", token=dono, corpo=corpo)
        conferir(status == 202 and isinstance(dados, dict) and dados.get("id_producao"), "POST do aluno devolve 202 com o id")
        url = f"{api}/producoes/{dados['id_producao']}"

        status, _ = http("GET", url)
        conferir(status == 401, "GET sem token é recusado")
        status, _ = http("GET", url, token=outro)
        conferir(status == 404, "GET de outro aluno devolve 404")

        dados = None
        for _ in range(tentativas):
            status, dados = http("GET", url, token=dono)
            # Um 503 isolado pode ser partida a frio; só o prazo esgotado é falha.
            if status == 200 and isinstance(dados, dict) and dados.get("status") == "CONCLUIDO":
                break
            dormir(5)
        else:
            raise Falha("a revisão não ficou pronta no prazo (confira o NAT, a DLQ e os logs)")
        sugestoes = dados.get("sugestoes")
        conferir(isinstance(sugestoes, list) and 1 <= len(sugestoes) <= 3, "a revisão traz de 1 a 3 orientações")
        # Depois de pronto o resultado, a recusa precisa continuar valendo.
        status, _ = http("GET", url, token=outro)
        conferir(status == 404, "GET de outro aluno continua em 404 com o resultado pronto")
    finally:
        for email in criados:
            try:
                cognito.admin_delete_user(UserPoolId=saidas["CognitoUserPoolId"], Username=email)
            except Exception as erro:  # noqa: BLE001 - a limpeza não pode esconder o resultado do teste
                print(f"aviso: usuário sintético não apagado ({type(erro).__name__})", file=sys.stderr)


def main(argumentos):
    if len(argumentos) != 1:
        print("uso: teste_fumaca.py <stack>", file=sys.stderr)
        return 2
    pilha = boto3.client("cloudformation", region_name=REGIAO).describe_stacks(StackName=argumentos[0])["Stacks"][0]
    saidas = {s["OutputKey"]: s["OutputValue"] for s in pilha["Outputs"]}
    try:
        verificar(saidas, boto3.client("cognito-idp", region_name=REGIAO))
    except Falha as falha:
        print(f"FALHOU: {falha}", file=sys.stderr)
        return 1
    print("Smoke test concluído. O aviso pelo WebSocket não é verificado aqui.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
