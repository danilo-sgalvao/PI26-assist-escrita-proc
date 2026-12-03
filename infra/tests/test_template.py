"""Regras do infra/template.yaml que o sam validate não confere (DEF-003, #150)."""
import importlib
import sys
import unittest
from pathlib import Path

import yaml

TEMPLATE = Path(__file__).resolve().parents[1] / "template.yaml"


class CarregadorCloudFormation(yaml.SafeLoader):
    """Aceita as tags curtas do CloudFormation (!Ref, !Sub, !GetAtt, !If...) como valores simples."""


def _tag_curta(loader, _sufixo, node):
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node, deep=True)
    return loader.construct_mapping(node, deep=True)


CarregadorCloudFormation.add_multi_constructor("!", _tag_curta)


class TemplateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.recursos = yaml.load(TEMPLATE.read_text(encoding="utf-8"), Loader=CarregadorCloudFormation)["Resources"]

    def test_toda_rota_da_api_rest_exige_cognito_DEF003(self):
        # A API não tem autorizador padrão: rota sem Auth fica aberta e chega à Lambda sem claims.
        rotas = []
        for funcao, recurso in self.recursos.items():
            if recurso.get("Type") != "AWS::Serverless::Function":
                continue
            for evento, definicao in (recurso["Properties"].get("Events") or {}).items():
                if definicao.get("Type") != "Api":
                    continue
                propriedades = definicao["Properties"]
                rotas.append(f"{propriedades['Method'].upper()} {propriedades['Path']}")
                with self.subTest(funcao=funcao, evento=evento, rota=rotas[-1]):
                    self.assertEqual((propriedades.get("Auth") or {}).get("Authorizer"), "Cognito")
        self.assertIn("POST /producoes", rotas)
        self.assertIn("GET /producoes/{id}/versoes", rotas)

    def test_tabela_de_despacho_cobre_exatamente_as_rotas_do_template(self):
        # Refatoração do escrita.py (Replace Conditional with Dispatch Table): rota no template sem função
        # responderia 404, e função sem rota seria código morto. POST /producoes é o fluxo inicial (ingestao).
        sys.path.insert(0, str(TEMPLATE.parent / "lambdas"))
        escrita = importlib.import_module("escrita")
        no_template = set()
        for nome in ("Ingestao", "Consulta"):
            for definicao in self.recursos[nome]["Properties"]["Events"].values():
                no_template.add((definicao["Properties"]["Method"].upper(), definicao["Properties"]["Path"]))
        no_template.discard(("POST", "/producoes"))
        self.assertEqual(set(escrita.ROTAS), no_template)

    def test_saude_continua_aberta_sem_autorizador_padrao(self):
        api = self.recursos["ApiRest"]["Properties"]
        self.assertNotIn("DefaultAuthorizer", api["Auth"])
        self.assertEqual(api["DefinitionBody"]["paths"]["/saude"]["get"]["security"], [])


if __name__ == "__main__":
    unittest.main()
