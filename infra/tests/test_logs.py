"""Os logs trazem o id da produção e nunca o texto do aluno nem o token (T106, RNF01 e RNF04)."""
import importlib
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambdas"))
ingestao = importlib.import_module("ingestao.app")
consulta = importlib.import_module("consulta.app")
ws = importlib.import_module("conexao_websocket.app")
processador = importlib.import_module("processador_bedrock.app")
ID = "e4a6d9f5-2069-4097-8faf-402e10fa08cc"
SEGREDO = "trecho-secreto-da-redacao"
FALHA = RuntimeError(SEGREDO)
CLAIMS = {"authorizer": {"claims": {"sub": "aluno-secreto"}}}


class TestLogs(unittest.TestCase):
    def conferir(self, captura, **esperado):
        registro = captura.records[-1]
        for campo, valor in esperado.items():
            self.assertEqual(getattr(registro, campo), valor)
        for r in captura.records:
            # Tudo que o formatador JSON da Lambda poderia imprimir: mensagem, campos extras e exceção.
            conteudo = repr(r.__dict__)
            self.assertNotIn(SEGREDO, conteudo)
            self.assertNotIn("aluno-secreto", conteudo)

    def evento_ingestao(self):
        return {"requestContext": CLAIMS, "body": json.dumps({"texto": SEGREDO, "consentimento": True})}

    def test_ingestao_registra_falha_sem_texto_RNF01(self):
        with patch.object(ingestao, "banco", side_effect=FALHA), self.assertLogs("ingestao.app", "ERROR") as captura:
            resultado = ingestao.lambda_handler(self.evento_ingestao(), None)
        self.assertEqual(resultado["statusCode"], 503)
        self.conferir(captura, erro="RuntimeError")
        self.assertTrue(captura.records[-1].id_producao)

    def test_ingestao_registra_o_mesmo_id_devolvido_ao_cliente(self):
        with patch.object(ingestao, "banco"), patch.object(ingestao.boto3, "client"), patch.dict(os.environ, {"BUCKET_REDACOES": "bucket"}), self.assertLogs("ingestao.app", "INFO") as captura:
            resultado = ingestao.lambda_handler(self.evento_ingestao(), None)
        self.conferir(captura, id_producao=json.loads(resultado["body"])["id_producao"])

    def test_consulta_registra_falha_com_id_RNF01(self):
        evento = {"requestContext": CLAIMS, "pathParameters": {"id": ID}}
        with patch.object(consulta, "banco", side_effect=FALHA), self.assertLogs("consulta.app", "ERROR") as captura:
            self.assertEqual(consulta.lambda_handler(evento, None)["statusCode"], 503)
        self.conferir(captura, id_producao=ID, erro="RuntimeError")

    def test_conexao_registra_falha_sem_identificar_o_aluno_RNF01(self):
        evento = {"requestContext": {"routeKey": "$connect", "connectionId": "c1", "authorizer": {"principalId": "aluno-secreto"}}}
        with patch.object(ws, "banco", side_effect=FALHA), self.assertLogs("conexao_websocket.app", "ERROR") as captura:
            self.assertEqual(ws.lambda_handler(evento, None)["statusCode"], 503)
        self.conferir(captura, rota="$connect", erro="RuntimeError")

    def test_processador_registra_falha_com_id_e_devolve_a_mensagem_RNF01(self):
        evento = {"Records": [{"messageId": "m1", "body": "{}"}]}
        with patch.object(processador, "ler_eventos_s3", return_value=[("bucket", "chave", "v1", ID)]), patch.object(processador, "processar", side_effect=FALHA), self.assertLogs("processador_bedrock.app", "ERROR") as captura:
            resultado = processador.lambda_handler(evento, None)
        self.assertEqual(resultado, {"batchItemFailures": [{"itemIdentifier": "m1"}]})
        self.conferir(captura, id_producao=ID, id_mensagem="m1", erro="RuntimeError")


if __name__ == "__main__":
    unittest.main()
