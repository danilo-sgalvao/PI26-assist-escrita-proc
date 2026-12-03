import io
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import teste_fumaca as fumaca

SAIDAS = {"UrlRest": "https://api/v1", "CognitoUserPoolId": "pool", "CognitoClientId": "cliente"}


class Api:
    """API simulada; cada defeito troca uma resposta."""

    def __init__(self, **defeitos):
        self.defeitos, self.consultas = defeitos, 0

    def __call__(self, metodo, url, token=None, corpo=None):
        d = self.defeitos
        if url.endswith("/saude"):
            return d.get("saude", 200), None
        if metodo == "POST":
            return (202, {"id_producao": "p1"}) if token else (d.get("post_aberto", 401), None)
        if not token:
            return d.get("get_aberto", 401), None
        if token == "token-2":
            return (d.get("vaza_depois", 404) if self.consultas else d.get("vaza", 404)), None
        self.consultas += 1
        if d.get("nunca_conclui") or self.consultas <= d.get("instavel", 0):
            return 503, None
        return 200, {"status": "CONCLUIDO", "sugestoes": d.get("sugestoes", ["orientação"])}


class TestFumaca(unittest.TestCase):
    def executar(self, falha_ao_apagar=False, **defeitos):
        self.cognito = MagicMock()
        self.cognito.initiate_auth.side_effect = [{"AuthenticationResult": {"IdToken": f"token-{n}"}} for n in (1, 2)]
        if falha_ao_apagar:
            self.cognito.admin_delete_user.side_effect = RuntimeError()
        self.saida = io.StringIO()
        with redirect_stdout(self.saida), redirect_stderr(self.saida):
            fumaca.verificar(SAIDAS, self.cognito, http=Api(**defeitos), dormir=lambda s: None, tentativas=3)

    def test_caminho_completo_apaga_os_usuarios(self):
        self.executar()
        self.assertEqual(self.cognito.admin_delete_user.call_count, 2)

    def test_tolera_503_passageiro(self):
        self.executar(instavel=2)

    def test_detecta_cada_defeito_e_ainda_limpa(self):
        defeitos = [{"saude": 500}, {"post_aberto": 202}, {"get_aberto": 200}, {"vaza": 200}, {"vaza_depois": 200},
                    {"nunca_conclui": True}, {"sugestoes": []}, {"sugestoes": ["a"] * 4}, {"sugestoes": None}]
        for defeito in defeitos:
            with self.subTest(defeito=defeito), self.assertRaises(fumaca.Falha):
                self.executar(**defeito)
            self.assertEqual(self.cognito.admin_delete_user.call_count, self.cognito.admin_create_user.call_count)

    def test_falha_na_limpeza_nao_esconde_o_resultado(self):
        self.executar(falha_ao_apagar=True)
        self.assertIn("não apagado", self.saida.getvalue())

    def test_nao_imprime_senha_token_nem_texto_RNF01(self):
        self.executar()
        senhas = [c.kwargs["Password"] for c in self.cognito.admin_set_user_password.call_args_list]
        self.assertEqual(len(set(senhas)), 2)
        for segredo in [*senhas, "token-1", "token-2", fumaca.REDACAO]:
            self.assertNotIn(segredo, self.saida.getvalue())

    def test_usa_so_enderecos_ficticios_e_sem_enviar_email(self):
        self.executar()
        for chamada in self.cognito.admin_create_user.call_args_list:
            self.assertTrue(chamada.kwargs["Username"].endswith("@example.com"))
            self.assertEqual(chamada.kwargs["MessageAction"], "SUPPRESS")


if __name__ == "__main__":
    unittest.main()
