"""Migração 003 (T74, #80): refatorações de banco, conferência dos dados e reversão, num PostgreSQL de teste."""
import os
import unittest
from pathlib import Path

import psycopg

MIGRACOES = Path(__file__).resolve().parents[1] / "migrations"
REVERTER_003 = MIGRACOES / "reverter" / "003_reverter.sql"
PAPEL_APP = os.getenv("TEST_APP_ROLE")
PRODUCAO = "00000000-0000-0000-0000-000000000003"
VERSAO = ("INSERT INTO versoes (producao_id,numero,tipo,etapa,versao_s3,sha256,qtd_palavras,palavras_alteradas) "
          "VALUES (%s,%s,'MARCADA',%s,'v','h',0,0)")
TRANSICAO = ("INSERT INTO transicoes_etapa (id,producao_id,de_etapa,para_etapa,versao_numero) "
             "VALUES (gen_random_uuid(),%s,'PLANEJAR','ESCREVER',%s)")


def aplicar_migracoes(conn):
    for arquivo in sorted(MIGRACOES.glob("*.sql")):
        conn.execute(arquivo.read_text(encoding="utf-8"))


@unittest.skipUnless(os.getenv("TEST_POSTGRES_DSN"), "PostgreSQL de teste não configurado")
class Migracao003Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dsn = os.environ["TEST_POSTGRES_DSN"]
        with psycopg.connect(cls.dsn) as conn:
            aplicar_migracoes(conn)

    def setUp(self):
        with psycopg.connect(self.dsn) as conn:
            for tabela in ("interacoes", "colagens", "transicoes_etapa", "versoes", "producoes", "atividades", "matriculas", "turmas", "usuarios"):
                conn.execute(f"DELETE FROM {tabela}")  # nosec B608 - nomes fixos do teste
            conn.execute("INSERT INTO usuarios (sub,email,nome,perfil) VALUES "
                         "('p','p@example.test','P','PROFESSOR'),('e','e@example.test','E','ESTUDANTE')")
            conn.execute("INSERT INTO turmas (id,professor_sub,nome) VALUES ('00000000-0000-0000-0000-000000000001','p','T')")
            conn.execute("INSERT INTO atividades (id,turma_id,professor_sub,titulo,tema,genero,prazo) VALUES "
                         "('00000000-0000-0000-0000-000000000002','00000000-0000-0000-0000-000000000001','p','A','B','OUTRO',now())")
            conn.execute("INSERT INTO producoes (id,atividade_id,estudante_sub) VALUES (%s,'00000000-0000-0000-0000-000000000002','e')",
                         (PRODUCAO,))

    def test_carrega_as_etapas_da_ers_na_ordem_T74(self):
        with psycopg.connect(self.dsn) as conn:
            self.assertEqual(conn.execute("SELECT codigo, ordem FROM etapas ORDER BY ordem").fetchall(),
                             [("PLANEJAR", 1), ("ESCREVER", 2), ("REVISAR", 3), ("REESCREVER", 4)])

    def test_add_lookup_table_recusa_etapa_fora_da_tabela_T74(self):
        with self.assertRaises(psycopg.errors.ForeignKeyViolation), psycopg.connect(self.dsn) as conn:
            conn.execute(VERSAO, (PRODUCAO, 1, "ESCRITA"))

    def test_add_foreign_key_recusa_transicao_para_versao_inexistente_T74(self):
        with psycopg.connect(self.dsn) as conn:
            conn.execute(VERSAO, (PRODUCAO, 1, "PLANEJAR"))
            conn.execute(TRANSICAO, (PRODUCAO, 1))
        with self.assertRaises(psycopg.errors.ForeignKeyViolation), psycopg.connect(self.dsn) as conn:
            conn.execute(TRANSICAO, (PRODUCAO, 7))

    def test_migracoes_rodam_de_novo_sem_duplicar_nem_alterar_dados_T74(self):
        with psycopg.connect(self.dsn) as conn:
            conn.execute(VERSAO, (PRODUCAO, 1, "PLANEJAR"))
            aplicar_migracoes(conn)
            self.assertEqual(conn.execute("SELECT count(*) FROM etapas").fetchone()[0], 4)
            self.assertEqual(conn.execute("SELECT etapa FROM versoes").fetchall(), [("PLANEJAR",)])

    def test_conferencia_para_a_migracao_se_houver_dado_invalido_T74(self):
        # Simula um banco anterior à 003 com uma linha inválida: a migração recusa, sem alterar o histórico.
        with psycopg.connect(self.dsn, autocommit=True) as conn:
            conn.execute(REVERTER_003.read_text(encoding="utf-8"))
            try:
                conn.execute(VERSAO, (PRODUCAO, 1, "ESCRITA"))
                with self.assertRaisesRegex(psycopg.errors.RaiseException, "etapa fora da tabela"):
                    conn.execute((MIGRACOES / "003_refatoracao_etapas_e_versoes.sql").read_text(encoding="utf-8"))
                self.assertEqual(conn.execute("SELECT etapa FROM versoes").fetchall(), [("ESCRITA",)])
            finally:
                conn.execute("DELETE FROM versoes")
                self.reaplicar_003(conn)

    def test_reversao_remove_restricoes_sem_apagar_dados_e_permite_reaplicar_T74(self):
        with psycopg.connect(self.dsn, autocommit=True) as conn:
            conn.execute(VERSAO, (PRODUCAO, 1, "PLANEJAR"))
            conn.execute(REVERTER_003.read_text(encoding="utf-8"))
            self.assertIsNone(conn.execute("SELECT to_regclass('etapas')").fetchone()[0])
            self.assertEqual(conn.execute("SELECT count(*) FROM versoes").fetchone()[0], 1)
            self.reaplicar_003(conn)
            self.assertEqual(conn.execute("SELECT count(*) FROM pg_constraint WHERE conname LIKE '%%etapa_fk' "
                                          "OR conname LIKE '%%versao_fk'").fetchone()[0], 8)

    @unittest.skipUnless(PAPEL_APP, "Papel da aplicação não configurado")
    def test_aplicacao_so_le_a_tabela_de_etapas_T74(self):
        with self.assertRaises(psycopg.errors.InsufficientPrivilege), psycopg.connect(self.dsn) as conn:
            conn.execute(f"SET ROLE {PAPEL_APP}")
            self.assertEqual(conn.execute("SELECT count(*) FROM etapas").fetchone()[0], 4)
            conn.execute("INSERT INTO etapas (codigo, ordem, nome) VALUES ('OUTRA', 4, 'Outra')")

    @staticmethod
    def reaplicar_003(conn):
        conn.execute((MIGRACOES / "003_refatoracao_etapas_e_versoes.sql").read_text(encoding="utf-8"))
        if PAPEL_APP:
            # O preparar-banco.sh roda o usuario-aplicacao.sql depois das migrações; aqui, só o efeito na tabela nova.
            conn.execute(f"REVOKE INSERT ON etapas FROM {PAPEL_APP}")


if __name__ == "__main__":
    unittest.main()
