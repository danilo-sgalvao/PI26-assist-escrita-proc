import base64
import importlib
import io
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambdas"))
ingestao = importlib.import_module("ingestao.app")
ws = importlib.import_module("conexao_websocket.app")
auth = importlib.import_module("autorizador.app")
consulta = importlib.import_module("consulta.app")
processador = importlib.import_module("processador_bedrock.app")
ID = "e4a6d9f5-2069-4097-8faf-402e10fa08cc"


def evento_s3(version="v1"):
    return {"Records": [{"eventSource": "aws:s3", "eventName": "ObjectCreated:Put",
            "s3": {"bucket": {"name": "bucket"}, "object": {
                "key": f"redacoes%2F{ID}.txt", "versionId": version}}}]}


def resposta_ferramenta(entrada, nome="registrar_orientacoes"):
    return {"stopReason": "tool_use", "output": {"message": {"content": [
        {"toolUse": {"toolUseId": "t1", "name": nome, "input": entrada}}]}}}


def conexao(linhas=None):
    conn = MagicMock()
    conn.__enter__.return_value = conn
    if linhas is not None:
        conn.execute.return_value.fetchone.return_value = linhas
    return conn


class TestLambdas(unittest.TestCase):
    def test_ingestao_exige_identidade_consentimento_e_persiste(self):
        self.assertEqual(ingestao.lambda_handler({}, None)["statusCode"], 401)
        event = {"requestContext": {"authorizer": {"claims": {"sub": "aluno"}}},
                 "body": json.dumps({"texto": "Texto do aluno."})}
        self.assertEqual(ingestao.lambda_handler(event, None)["statusCode"], 400)
        event["body"] = json.dumps({"texto": "Texto do aluno.", "consentimento": True})
        conn, s3 = conexao(), MagicMock()
        with patch.object(ingestao, "banco", return_value=conn), patch.object(ingestao.boto3, "client", return_value=s3), patch.dict(os.environ, {"BUCKET_REDACOES": "bucket"}):
            result = ingestao.lambda_handler(event, None)
        self.assertEqual(result["statusCode"], 202)
        self.assertEqual(json.loads(result["body"])["status"], "PROCESSANDO")
        s3.put_object.assert_called_once()
        self.assertEqual(s3.put_object.call_args.kwargs["Body"], b"Texto do aluno.")
        conn.execute.assert_called_once()

    def test_ingestao_nao_confirma_se_s3_falhar(self):
        event = {"requestContext": {"authorizer": {"claims": {"sub": "aluno"}}},
                 "body": json.dumps({"texto": "texto", "consentimento": True})}
        s3 = MagicMock(); s3.put_object.side_effect = RuntimeError()
        with patch.object(ingestao, "banco", return_value=conexao()), patch.object(ingestao.boto3, "client", return_value=s3), patch.dict(os.environ, {"BUCKET_REDACOES": "bucket"}):
            self.assertEqual(ingestao.lambda_handler(event, None)["statusCode"], 503)

    def test_websocket_exige_identidade_e_registra_ou_remove(self):
        event = {"requestContext": {"routeKey": "$connect", "connectionId": "abc"}}
        self.assertEqual(ws.lambda_handler(event, None)["statusCode"], 401)
        event["requestContext"]["authorizer"] = {"principalId": "aluno"}
        conn = conexao()
        with patch.object(ws, "banco", return_value=conn):
            self.assertEqual(ws.lambda_handler(event, None)["statusCode"], 200)
            event["requestContext"]["routeKey"] = "$disconnect"
            self.assertEqual(ws.lambda_handler(event, None)["statusCode"], 200)
        self.assertEqual(conn.execute.call_count, 2)

    def test_autorizador_valida_pool_cliente_e_token_no_cognito(self):
        claims = {"iss": "pool", "client_id": "cliente", "token_use": "access", "sub": "aluno"}
        payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
        event = {"queryStringParameters": {"token": "x." + payload + ".x"}, "methodArn": "arn"}
        cognito = MagicMock(); cognito.get_user.return_value = {"UserAttributes": [{"Name": "sub", "Value": "aluno"}]}
        with patch.object(auth.boto3, "client", return_value=cognito), patch.dict(os.environ, {"COGNITO_ISSUER": "pool", "COGNITO_CLIENT_ID": "cliente"}):
            self.assertEqual(auth.lambda_handler(event, None)["principalId"], "aluno")
            cognito.get_user.side_effect = ValueError()
            with self.assertRaises(Exception): auth.lambda_handler(event, None)

    def test_analise_le_texto_numerado_e_so_exibe_catalogo_e_trecho_D1(self):
        texto = "Primeira ideia do texto. Segunda frase da introdução.\n\nUm argumento sem exemplo."
        bedrock = MagicMock()
        bedrock.converse.return_value = resposta_ferramenta({"itens": [
            {"codigo": "ARGUMENTO_SEM_SUSTENTACAO", "paragrafo": 2, "frase": 1},
            {"codigo": "FRASE_LONGA", "paragrafo": 1, "frase": 2},
            {"codigo": "ARGUMENTO_SEM_SUSTENTACAO", "paragrafo": 2, "frase": 1}]})
        with patch.object(processador.boto3, "client", return_value=bedrock), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
            saida = processador.analisar(texto)
        self.assertEqual(saida, [
            f"Parágrafo 2, frase 1 — “Um argumento sem exemplo.”: {processador.ITENS['ARGUMENTO_SEM_SUSTENTACAO']['texto']}",
            f"Parágrafo 1, frase 2 — “Segunda frase da introdução.”: {processador.ITENS['FRASE_LONGA']['texto']}"])
        pedido = bedrock.converse.call_args.kwargs["messages"][0]["content"][0]["text"]
        self.assertIn("[P1F2, 4 palavras] Segunda frase da introdução.", pedido)
        self.assertIn("[P2F1, 4 palavras] Um argumento sem exemplo.", pedido)
        self.assertIn("- FRASE_LONGA (indique a frase): ", pedido)
        self.assertIn("- INTRODUCAO_APRESENTA_TEMA: ", pedido)
        config = bedrock.converse.call_args.kwargs["toolConfig"]
        self.assertEqual(config["toolChoice"], {"tool": {"name": processador.FERRAMENTA}})
        esquema = config["tools"][0]["toolSpec"]["inputSchema"]["json"]["properties"]["itens"]
        self.assertEqual(esquema["items"]["properties"]["codigo"]["enum"], list(processador.ITENS))

    def test_analise_usa_reserva_para_saida_fora_do_formato_FA02(self):
        # A primeira é a resposta real do Nova Lite ao prompt antigo, que pedia o array como texto.
        invalidas = [
            {"stopReason": "end_turn", "output": {"message": {"content": [{"text": '```json\n{\n  "paragrafos": 5,\n  "frases": 18\n}\n```'}]}}},
            resposta_ferramenta({"itens": [{"codigo": "texto inventado", "paragrafo": 1}]}),
            resposta_ferramenta({"itens": []}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}] * 4}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 3}]}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1, "frase": 9}]}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": True}]}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1, "texto": "Troque por..."}]}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}], "comentario": "Reescreva assim"}),
            resposta_ferramenta({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}]}, nome="outra_ferramenta"),
            {"stopReason": "tool_use", "output": {"message": {"content": [{"text": "Sugiro reescrever assim:"}, {"toolUse": {"toolUseId": "t1", "name": processador.FERRAMENTA, "input": {"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}]}}}]}}},
            {"stopReason": "max_tokens", "output": {"message": {"content": [{"toolUse": {"toolUseId": "t1", "name": processador.FERRAMENTA, "input": {"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}]}}}]}}},
        ]
        for resposta in invalidas:
            bedrock = MagicMock()
            bedrock.converse.return_value = resposta
            with self.subTest(resposta=resposta), patch.object(processador.boto3, "client", return_value=bedrock), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
                self.assertEqual(processador.analisar("Uma frase. Outra frase.\n\nSegundo parágrafo."), [processador.RESERVA])

    def test_analise_descarta_item_em_posicao_sem_sentido(self):
        texto = "Introdução do texto.\n\nConclusão do texto."
        casos = [
            ({"itens": [{"codigo": "CONCLUSAO_RETOMA_TESE", "paragrafo": 1}, {"codigo": "FRASE_LONGA", "paragrafo": 2, "frase": 1}]},
             [f"Parágrafo 2, frase 1 — “Conclusão do texto.”: {processador.ITENS['FRASE_LONGA']['texto']}"]),
            ({"itens": [{"codigo": "LIGACAO_ENTRE_PARAGRAFOS", "paragrafo": 1}, {"codigo": "TEXTO_SEM_DIVISAO", "paragrafo": 1}]},
             [processador.RESERVA]),
        ]
        for entrada, esperado in casos:
            bedrock = MagicMock(); bedrock.converse.return_value = resposta_ferramenta(entrada)
            with self.subTest(entrada=entrada), patch.object(processador.boto3, "client", return_value=bedrock), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
                self.assertEqual(processador.analisar(texto), esperado)

    def test_analise_descarta_item_de_frase_sem_a_frase(self):
        # Revisão do PR #136: sem a frase, o trecho citado seria a primeira frase do parágrafo, que pode não ser a apontada.
        self.assertTrue(all(item["alvo"] in {"FRASE", "PARAGRAFO", "TEXTO"} for item in processador.ITENS.values()))
        texto = "Introdução curta. Uma frase longa demais.\n\nConclusão do texto."
        casos = [
            ({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}, {"codigo": "PONTUACAO", "paragrafo": 1, "frase": 2}]},
             [f"Parágrafo 1, frase 2 — “Uma frase longa demais.”: {processador.ITENS['PONTUACAO']['texto']}"]),
            ({"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1}]}, [processador.RESERVA]),
            # Item do parágrafo que vem com frase: a frase é ignorada, e o trecho é o início do parágrafo.
            ({"itens": [{"codigo": "INTRODUCAO_APRESENTA_TEMA", "paragrafo": 1, "frase": 2}]},
             [f"Parágrafo 1 — “Introdução curta.”: {processador.ITENS['INTRODUCAO_APRESENTA_TEMA']['texto']}"]),
        ]
        for entrada, esperado in casos:
            bedrock = MagicMock(); bedrock.converse.return_value = resposta_ferramenta(entrada)
            with self.subTest(entrada=entrada), patch.object(processador.boto3, "client", return_value=bedrock), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
                self.assertEqual(processador.analisar(texto), esperado)

    def test_banco_usa_timeout_de_conexao_configuravel(self):
        comum = importlib.import_module("comum")
        ambiente = {"DB_HOST": "banco.exemplo", "DB_USER": "app", "DB_NAME": "entrelinhas", "DB_CA_PATH": "ca.pem"}
        for extra, esperado in [({}, 10), ({"DB_CONNECT_TIMEOUT": "3"}, 3)]:
            with self.subTest(extra=extra), patch.object(comum.boto3, "client"), patch.object(comum.psycopg, "connect") as conectar, patch.dict(os.environ, {**ambiente, **extra}, clear=True):
                comum.banco()
            self.assertEqual(conectar.call_args.kwargs["connect_timeout"], esperado)
            self.assertEqual(conectar.call_args.kwargs["sslmode"], "verify-full")

    def test_pedido_ao_modelo_nao_contem_identificador_do_estudante_RNF04(self):
        tabela = MagicMock(); tabela.get_item.return_value = {}
        dynamo = MagicMock(); dynamo.Table.return_value = tabela
        s3 = MagicMock(); s3.get_object.return_value = {"Body": io.BytesIO("Uma redação inventada.".encode())}
        bedrock = MagicMock(); bedrock.converse.return_value = resposta_ferramenta({"itens": [{"codigo": "REVISAO_GERAL", "paragrafo": 1}]})
        conn = conexao(("sub-7f3a-identificador",)); conn.execute.return_value.fetchall.return_value = []
        def cliente(service, **kwargs): return {"s3": s3, "bedrock-runtime": bedrock, "apigatewaymanagementapi": MagicMock()}[service]
        with patch.object(processador, "banco", return_value=conn), patch.object(processador.boto3, "resource", return_value=dynamo), patch.object(processador.boto3, "client", side_effect=cliente), patch.dict(os.environ, {"TABELA_SUGESTOES": "tabela", "WEBSOCKET_ENDPOINT": "https://example.com", "BEDROCK_MODEL_ID": "modelo"}):
            processador.processar("bucket", f"redacoes/{ID}.txt", "v1", ID)
        self.assertIn("Uma redação inventada.", str(bedrock.converse.call_args))
        self.assertNotIn("sub-7f3a-identificador", str(bedrock.converse.call_args))

    def test_sqs_valida_origem_versao_e_relata_apenas_falha(self):
        mensagem = {"messageId": "a", "body": json.dumps(evento_s3())}
        invalida = {"messageId": "b", "body": "{}"}
        with patch.dict(os.environ, {"BUCKET_REDACOES": "bucket"}), patch.object(processador, "processar") as executar:
            result = processador.lambda_handler({"Records": [mensagem, invalida]}, None)
            self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "b"}]})
            executar.assert_called_once_with("bucket", f"redacoes/{ID}.txt", "v1", ID)
            with self.assertRaises(ValueError): processador.ler_eventos_s3(json.dumps(evento_s3("null")))

    def test_leitura_s3_aceita_limite_e_rejeita_um_byte_a_mais(self):
        with patch.object(processador, "MAX_BYTES", 4):
            self.assertEqual(processador.ler_texto_s3({"Body": io.BytesIO(b"abcd")}), "abcd")
            with self.assertRaisesRegex(ValueError, "Redação excede limite"):
                processador.ler_texto_s3({"Body": io.BytesIO(b"abcde")})
            # Mesma função para o pedido de apoio e o conteúdo da produção (antes, três cópias do bloco).
            with self.assertRaisesRegex(ValueError, "Pedido excede limite"):
                processador.ler_texto_s3({"Body": io.BytesIO(b"abcde")}, "Pedido")

    def test_processamento_salva_e_notifica_usuario(self):
        tabela = MagicMock(); tabela.get_item.return_value = {}
        dynamo = MagicMock(); dynamo.Table.return_value = tabela
        s3 = MagicMock(); s3.get_object.return_value = {"Body": io.BytesIO(b"uma redacao.")}
        gateway = MagicMock()
        conn = conexao(("aluno",)); conn.execute.return_value.fetchall.return_value = [("conexao",)]
        def cliente(service, **kwargs): return {"s3": s3, "apigatewaymanagementapi": gateway}[service]
        with patch.object(processador, "banco", return_value=conn), patch.object(processador.boto3, "resource", return_value=dynamo), patch.object(processador.boto3, "client", side_effect=cliente), patch.object(processador, "analisar", return_value=["orientacao"]), patch.dict(os.environ, {"TABELA_SUGESTOES": "tabela", "WEBSOCKET_ENDPOINT": "https://example.com"}):
            processador.processar("bucket", f"redacoes/{ID}.txt", "v1", ID)
        s3.get_object.assert_called_once_with(Bucket="bucket", Key=f"redacoes/{ID}.txt", VersionId="v1")
        tabela.put_item.assert_called_once()
        gateway.post_to_connection.assert_called_once()

    def test_consulta_nega_acesso_a_outro_aluno(self):
        event = {"requestContext": {"authorizer": {"claims": {"sub": "outro"}}}, "pathParameters": {"id": ID}}
        conn = conexao(); conn.execute.return_value.fetchone.return_value = None
        with patch.object(consulta, "banco", return_value=conn):
            self.assertEqual(consulta.lambda_handler(event, None)["statusCode"], 404)
        self.assertEqual(conn.execute.call_args.args[1], (ID, "outro"))


if __name__ == "__main__":
    unittest.main()
