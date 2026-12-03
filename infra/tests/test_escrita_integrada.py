"""Caminho completo com PostgreSQL descartável e S3/DynamoDB locais em memória."""
import importlib
import io
import json
import os
import sys
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

import psycopg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lambdas"))
escrita = importlib.import_module("escrita")
processador = importlib.import_module("processador_bedrock.app")


@unittest.skipUnless(os.getenv("TEST_POSTGRES_DSN"), "PostgreSQL de teste não configurado")
class EscritaIntegrada(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ["TEST_POSTGRES_DSN"]
        with psycopg.connect(cls.dsn) as conn:
            for file in sorted((Path(__file__).resolve().parents[1] / "migrations").glob("*.sql")):
                conn.execute(file.read_text(encoding="utf-8"))

    def setUp(self):
        with psycopg.connect(self.dsn) as conn:
            for table in ("interacoes", "colagens", "transicoes_etapa", "versoes", "producoes", "atividades", "matriculas", "turmas", "usuarios"):
                conn.execute(f"DELETE FROM {table}")
        self.objects = {}
        self.items = {}
        self.messages = []
        suite = self

        class S3:
            def put_object(self, Bucket, Key, Body, **kwargs):
                version = f"v{len(suite.objects) + 1}"
                suite.objects[(Key, version)] = Body
                return {"VersionId": version}
            def get_object(self, Bucket, Key, VersionId):
                return {"Body": io.BytesIO(suite.objects[(Key, VersionId)])}

        def como_dynamodb(valor):
            # O DynamoDB real devolve todo número como Decimal (DEF-004).
            if isinstance(valor, dict):
                return {k: como_dynamodb(v) for k, v in valor.items()}
            if isinstance(valor, list):
                return [como_dynamodb(v) for v in valor]
            return Decimal(valor) if isinstance(valor, int) and not isinstance(valor, bool) else valor

        class Table:
            def put_item(self, Item, **kwargs):
                suite.items[(Item["id_producao"], Item["id_interacao"])] = Item
            def get_item(self, Key, **kwargs):
                item = suite.items.get((Key["id_producao"], Key["id_interacao"]))
                return {"Item": como_dynamodb(item) if item else None}

        class Dynamo:
            def Table(self, name):
                return Table()

        class Gateway:
            def post_to_connection(self, **kwargs):
                suite.messages.append(kwargs)

        self.s3 = S3()
        self.dynamo = Dynamo()
        self.gateway = Gateway()
        self.patches = [
            patch.object(escrita, "banco", lambda: psycopg.connect(self.dsn)),
            patch.object(escrita, "s3", lambda: self.s3),
            patch.object(escrita.boto3, "resource", return_value=self.dynamo),
            patch.object(processador, "banco", lambda: psycopg.connect(self.dsn)),
            patch.object(processador.boto3, "client", side_effect=lambda service, **kwargs: {"s3": self.s3, "apigatewaymanagementapi": self.gateway}[service]),
            patch.object(processador, "analisar", return_value=[{"codigo": "REVISAO_GERAL", "tipo": "PERGUNTA",
                                                                 "texto": "Revise seu texto.", "inicio": 0, "fim": 16}]),
            patch.dict(os.environ, {"BUCKET_REDACOES": "bucket", "TABELA_INTERACOES": "interacoes", "WEBSOCKET_ENDPOINT": "https://example.com"}),
        ]
        for item in self.patches:
            item.start()
        self.addCleanup(lambda: [item.stop() for item in reversed(self.patches)])

    def call(self, method, resource, claims, data=None, params=None, query=None):
        event = {"httpMethod": method, "resource": resource, "requestContext": {"authorizer": {"claims": claims}},
                 "pathParameters": params, "queryStringParameters": query}
        if data is not None:
            event["body"] = json.dumps(data)
        response = escrita.handler(event)
        return response["statusCode"], json.loads(response["body"])

    @unittest.skipUnless(os.getenv("TEST_APP_ROLE"), "Papel da aplicação não configurado")
    def test_historico_rejeita_update_e_delete(self):
        for table in ("versoes", "transicoes_etapa", "colagens"):
            for operation in ("UPDATE", "DELETE"):
                statement = (f"UPDATE {table} SET " +
                             {"versoes": "tipo='MARCADA'", "transicoes_etapa": "de_etapa='PLANEJAR'",
                              "colagens": "qtd_caracteres=0"}[table] + " WHERE false") if operation == "UPDATE" else f"DELETE FROM {table} WHERE false"
                with psycopg.connect(self.dsn) as conn:
                    conn.execute(f"SET ROLE {os.environ['TEST_APP_ROLE']}")
                    with self.assertRaises(psycopg.errors.InsufficientPrivilege, msg=f"{operation} {table}"):
                        conn.execute(statement)

    @unittest.skipUnless(os.getenv("TEST_APP_ROLE"), "Papel da aplicação não configurado")
    def test_websocket_registra_conexao_com_papel_da_aplicacao_DEF003(self):
        # Mesmo comando do conexao_websocket: o ON CONFLICT DO UPDATE exige UPDATE em aluno_sub.
        upsert = ("INSERT INTO conexoes (connection_id, aluno_sub) VALUES (%s,%s) "
                  "ON CONFLICT (connection_id) DO UPDATE SET aluno_sub=EXCLUDED.aluno_sub")
        with psycopg.connect(self.dsn) as conn:
            conn.execute(f"SET ROLE {os.environ['TEST_APP_ROLE']}")
            conn.execute(upsert, ("def003", "aluno-a"))
            conn.execute(upsert, ("def003", "aluno-b"))
            self.assertEqual(conn.execute("SELECT aluno_sub FROM conexoes WHERE connection_id='def003'").fetchone()[0], "aluno-b")
            conn.execute("DELETE FROM conexoes WHERE connection_id='def003'")
        with psycopg.connect(self.dsn) as conn:
            conn.execute(f"SET ROLE {os.environ['TEST_APP_ROLE']}")
            with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                conn.execute("UPDATE conexoes SET connection_id='outra' WHERE false")

    def test_caminho_completo_e_autorizacao(self):
        teacher = {"sub": "prof", "email": "prof@example.test", "cognito:groups": "[professores]"}
        student = {"sub": "aluno", "email": "aluno@example.test", "cognito:groups": "[estudantes]"}
        stranger = {"sub": "outro", "email": "outro@example.test", "cognito:groups": "[estudantes]"}
        status, turma = self.call("POST", "/turmas", teacher, {"nome": "7º ano"})
        self.assertEqual(status, 200)
        tid = turma["id"]
        self.assertEqual(self.call("POST", "/turmas/{id}/estudantes", teacher,
                                   {"email": student["email"], "consentimento_responsavel": True}, {"id": tid})[0], 200)
        self.assertEqual(self.call("GET", "/eu", student)[0], 200)
        self.assertEqual(self.call("POST", "/eu/termo", student, {})[0], 200)
        status, act = self.call("POST", "/atividades", teacher,
                                {"turma_id": tid, "titulo": "Opinião", "tema": "Água", "genero": "ARTIGO_DE_OPINIAO",
                                 "prazo": "2099-12-31T00:00:00Z"})
        self.assertEqual(status, 200)
        aid = act["id"]
        self.assertEqual(len(self.call("GET", "/atividades", student)[1]), 1)
        self.assertEqual(self.call("GET", "/atividades/{id}", stranger, params={"id": aid})[0], 404)
        status, created = self.call("POST", "/atividades/{id}/producoes", student, {}, {"id": aid})
        self.assertEqual(status, 200)
        pid = created["id"]
        self.assertEqual(self.call("GET", "/producoes/{id}", stranger, params={"id": pid})[0], 404)
        status, first = self.call("POST", "/producoes/{id}/versoes", student,
                                  {"planejamento": "Ideias", "texto": ""}, {"id": pid})
        self.assertEqual(status, 201)
        self.assertEqual(first["numero"], 1)
        self.assertEqual(self.call("POST", "/producoes/{id}/versoes", student,
                                   {"planejamento": "Ideias", "texto": ""}, {"id": pid})[1]["numero"], 1)
        for etapa, content in (("ESCREVER", "Primeira redação."), ("REVISAR", "Primeira redação."),
                               ("REESCREVER", "Texto reescrito.")):
            status, result = self.call("POST", "/producoes/{id}/etapa", student,
                                       {"para": etapa, "planejamento": "Ideias", "texto": content}, {"id": pid})
            self.assertEqual(status, 200, result)
        status, support = self.call("POST", "/producoes/{id}/apoios", student,
                                    {"mensagem": "Como revisar?", "trecho_selecionado": "", "planejamento": "Ideias",
                                     "texto": "Texto reescrito."}, {"id": pid})
        self.assertEqual(status, 202, support)
        iid = support["id_interacao"]
        pedido_key = f"pedidos/{pid}/{iid}.json"
        pedido_version = next(v for key, v in self.objects if key == pedido_key)
        s3_event = {"Records": [{"eventSource": "aws:s3", "eventName": "ObjectCreated:Put",
                                 "s3": {"bucket": {"name": "bucket"},
                                        "object": {"key": pedido_key, "versionId": pedido_version}}}]}
        outcome = processador.lambda_handler({"Records": [{"messageId": "m1", "body": json.dumps(s3_event)}]}, None)
        self.assertEqual(outcome, {"batchItemFailures": []})
        self.assertEqual(len(self.items), 1)
        status, result = self.call("GET", "/producoes/{id}/apoios/{id_interacao}", student,
                                   params={"id": pid, "id_interacao": iid})
        self.assertEqual(status, 200, result)
        self.assertEqual(result["orientacoes"][0]["texto"], "Revise seu texto.")
        self.assertEqual((result["orientacoes"][0]["inicio"], result["orientacoes"][0]["fim"]), (0, 16))
        status, lista = self.call("GET", "/producoes/{id}/apoios", student, params={"id": pid})
        self.assertEqual(status, 200, lista)
        self.assertEqual(lista[0]["status"], "CONCLUIDA")
        self.assertEqual(self.call("GET", "/producoes/{id}/comparacao", student, params={"id": pid})[0], 200)
        status, indicators = self.call("GET", "/producoes/{id}/indicadores", student, params={"id": pid})
        self.assertEqual(status, 200)
        self.assertIn("tempo_por_etapa_segundos", indicators)
        self.assertEqual(sum(item["total"] for item in indicators["apoios"]), 1)
        self.assertEqual(self.call("POST", "/producoes/{id}/submissao", student,
                                   {"planejamento": "Ideias", "texto": "Versão final."}, {"id": pid})[0], 200)
        self.assertEqual(self.call("POST", "/producoes/{id}/versoes", student,
                                   {"planejamento": "Ideias", "texto": "Mudança indevida"}, {"id": pid})[0], 409)
        self.assertEqual(self.call("GET", "/atividades/{id}/acompanhamento", teacher, params={"id": aid})[1][0]["status"], "SUBMETIDA")


class RegistroDeFalha(unittest.TestCase):
    def test_falha_inesperada_registra_tipo_sem_dados_pessoais_DEF003(self):
        class FalhaDoBanco(Exception):
            sqlstate = "23505"

        evento = {"httpMethod": "GET", "resource": "/eu",
                  "requestContext": {"authorizer": {"claims": {"sub": "s", "email": "aluno@example.test"}}}}
        falha = FalhaDoBanco("Key (email)=(aluno@example.test) already exists")
        with patch.object(escrita, "executar", side_effect=falha), self.assertLogs(escrita.log, level="ERROR") as registro:
            resposta = escrita.handler(evento)
        self.assertEqual(resposta["statusCode"], 503)
        saida = "\n".join(registro.output)
        self.assertIn("FalhaDoBanco", saida)
        self.assertIn("23505", saida)
        self.assertIn("GET /eu", saida)
        self.assertNotIn("aluno@example.test", saida)


class OrientacoesEstruturadas(unittest.TestCase):
    def test_modelo_devolve_codigo_categoria_e_trecho_do_catalogo(self):
        class Bedrock:
            def converse(self, **kwargs):
                return {"stopReason": "tool_use", "output": {"message": {"content": [{"toolUse": {
                    "name": "registrar_orientacoes", "input": {"itens": [{"codigo": "REVISAO_GERAL", "paragrafo": 1}]}}}]}}}
        with patch.object(processador.boto3, "client", return_value=Bedrock()), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
            items = processador.analisar("Minha redação original.\n\nSegundo parágrafo.", "Como revisar?", "Tema: água", devolver_itens=True)
        self.assertEqual(items[0]["codigo"], "REVISAO_GERAL")
        self.assertEqual(items[0]["tipo"], "PERGUNTA")
        self.assertTrue(items[0]["texto"].endswith(processador.ITENS["REVISAO_GERAL"]["texto"]))
        self.assertNotIn("código inventado", str(items))


class AnalisadorFalsoTest(unittest.TestCase):
    def test_ci_analisa_sem_chamar_bedrock(self):
        with patch.object(processador.boto3, "client", side_effect=AssertionError("rede não permitida")):
            items = processador.analisar("Texto sintético.", analisador=processador.AnalisadorFalso())
        self.assertTrue(items)
        self.assertIn(processador.ITENS["REVISAO_GERAL"]["texto"], items[-1])


class PrivacidadeModelo(unittest.TestCase):
    def test_omite_identificadores_explicitos_do_texto_e_pedido(self):
        class Bedrock:
            def converse(self, **kwargs):
                self.request = kwargs
                return {"stopReason": "tool_use", "output": {"message": {"content": [{"toolUse": {
                    "name": "registrar_orientacoes", "input": {"itens": [{"codigo": "REVISAO_GERAL", "paragrafo": 1}]}}}]}}}
        bedrock = Bedrock()
        with patch.object(processador.boto3, "client", return_value=bedrock), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
            processador.analisar("Contate aluno@example.test.\n\nMeu CPF é 123.456.789-00.",
                                "Meu telefone é (11) 91234-5678.")
        payload = str(bedrock.request)
        for identifier in ("aluno@example.test", "123.456.789-00", "(11) 91234-5678"):
            self.assertNotIn(identifier, payload)


class PosicaoOrientacao(unittest.TestCase):
    def test_referencia_trecho_da_versao_lida(self):
        class Bedrock:
            def converse(self, **kwargs):
                return {"stopReason": "tool_use", "output": {"message": {"content": [{"toolUse": {
                    "name": "registrar_orientacoes", "input": {"itens": [{"codigo": "FRASE_LONGA", "paragrafo": 1, "frase": 1}]}}}]}}}
        texto = "Esta é a primeira frase.\n\nOutro parágrafo."
        with patch.object(processador.boto3, "client", return_value=Bedrock()), patch.dict(os.environ, {"BEDROCK_MODEL_ID": "modelo"}):
            item = processador.analisar(texto, devolver_itens=True)[0]
        self.assertEqual(texto[item["inicio"]:item["fim"]], "Esta é a primeira frase.")


class ComparacaoTexto(unittest.TestCase):
    def test_insercao_remocao_e_substituicao(self):
        self.assertEqual(escrita.diferenca("um texto", "um novo texto"), 1)
        self.assertIn({"tipo": "INSERIDO", "texto": "novo"}, escrita.trechos_comparacao("um texto", "um novo texto"))
        self.assertIn({"tipo": "REMOVIDO", "texto": "antigo"}, escrita.trechos_comparacao("um texto antigo", "um texto"))
        partes = escrita.trechos_comparacao("ideia boa.", "ideia clara!")
        self.assertIn({"tipo": "REMOVIDO", "texto": "boa ."}, partes)
        self.assertIn({"tipo": "INSERIDO", "texto": "clara !"}, partes)
