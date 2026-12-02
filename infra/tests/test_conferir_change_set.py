import io
import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import conferir_change_set as conferir


def mudanca(tipo, acao, substituicao=None):
    return {"ResourceChange": {"LogicalResourceId": "Recurso", "ResourceType": tipo, "Action": acao, "Replacement": substituicao}}


def executar(*mudancas, **extras):
    entrada = io.StringIO(json.dumps({"Status": "CREATE_COMPLETE", "Changes": list(mudancas), **extras}))
    with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
        return conferir.main(entrada)


class TestConferirChangeSet(unittest.TestCase):
    def test_recusa_substituir_ou_remover_recurso_de_dados_RN04(self):
        for tipo in conferir.TIPOS_COM_DADOS:
            for acao, substituicao in (("Modify", "True"), ("Modify", "Conditional"), ("Remove", None), ("Dynamic", None)):
                with self.subTest(tipo=tipo, acao=acao, substituicao=substituicao):
                    self.assertEqual(executar(mudanca(tipo, acao, substituicao)), 1)

    def test_aceita_criar_e_alterar_recurso_de_dados_no_lugar(self):
        self.assertEqual(executar(mudanca("AWS::S3::Bucket", "Add"), mudanca("AWS::DynamoDB::Table", "Modify", "False")), 0)

    def test_aceita_substituir_recurso_sem_dados(self):
        self.assertEqual(executar(mudanca("AWS::ApiGateway::Deployment", "Remove"), mudanca("AWS::Lambda::Version", "Modify", "True")), 0)

    def test_um_risco_entre_varias_mudancas_basta(self):
        self.assertEqual(executar(mudanca("AWS::Lambda::Function", "Modify", "False"), mudanca("AWS::S3::Bucket", "Remove")), 1)

    def test_recusa_change_set_incompleto_ou_paginado(self):
        self.assertEqual(executar(Status="CREATE_IN_PROGRESS"), 1)
        self.assertEqual(executar(NextToken="mais"), 1)


if __name__ == "__main__":
    unittest.main()
