"""Roda o implantar.sh com aws e sam de mentira que respondem como no Git Bash do Windows (T104, #110)."""
import os
import shutil
import subprocess  # nosec B404 - executa só o script do repositório, com dublês
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "implantar.sh"
BASH = shutil.which("bash")
CHANGE_SET = "arn:aws:cloudformation:us-east-2:123456789012:changeSet/samcli-deploy1/abc"

# A AWS CLI do Windows termina cada linha com \r\n.
AWS = r"""#!/usr/bin/env bash
echo "aws $*" >> "$REGISTRO_TESTE"
case "$*" in
  *"describe-stacks --stack-name entrelinhas-base"*)
    case "$*" in
      *DatabaseHost*) v=banco.exemplo ;;
      *DatabaseUserArn*) v=arn:aws:rds-db:us-east-2:123456789012:dbuser:db-X/app ;;
      *DatabaseUser*) v=app ;;
      *PrivateSubnets*) v=subnet-a,subnet-b ;;
      *LambdaSecurityGroups*) v=sg-a ;;
      *) v=None ;;
    esac
    printf '%s\r\n' "$v" ;;
  *"describe-stacks --stack-name entrelinhas-dev"*) printf 'REVIEW_IN_PROGRESS\r\n' ;;
  *describe-change-set*) printf '{"Status": "CREATE_COMPLETE", "Changes": []}\r\n' ;;
  *"wait stack-update-complete"*) echo "stack nova esperada com update" >&2; exit 1 ;;
esac
"""

SAM = r"""#!/usr/bin/env bash
echo "sam $*" >> "$REGISTRO_TESTE"
if [ "$1" = deploy ]; then printf 'Changeset created successfully. %s\r\n' "$CHANGE_SET_TESTE"; fi
"""


@unittest.skipUnless(BASH, "bash indisponível")
class ImplantarTest(unittest.TestCase):
    def executar(self, **extras):
        pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, pasta)
        for nome, conteudo in (("aws", AWS), ("sam", SAM)):
            arquivo = Path(pasta) / nome
            arquivo.write_text(conteudo, encoding="utf-8", newline="\n")
            arquivo.chmod(0o755)  # nosec B103 - dublê executável numa pasta temporária
        self.registro = Path(pasta) / "registro.txt"
        env = {**os.environ, "PATH": f"{pasta}{os.pathsep}{os.environ['PATH']}",
               "REGISTRO_TESTE": str(self.registro), "CHANGE_SET_TESTE": CHANGE_SET, **extras}
        env.pop("SAM", None)
        return subprocess.run([BASH, str(SCRIPT), "dev"], env=env, capture_output=True, text=True,  # nosec B603
                              timeout=60, check=False)

    def test_saidas_com_crlf_e_banco_proprio_do_ambiente_T104(self):
        resultado = self.executar()
        self.assertEqual(resultado.returncode, 0, resultado.stderr)
        registro = self.registro.read_bytes()
        self.assertNotIn(b"\r", registro)
        deploy = next(linha for linha in registro.decode().splitlines() if linha.startswith("sam deploy"))
        for parametro in ("DatabaseHost=banco.exemplo", "DatabaseName=entrelinhas_dev",
                          "PrivateSubnets=subnet-a,subnet-b", "LambdaSecurityGroups=sg-a"):
            self.assertIn(parametro, deploy)
        self.assertIn(f"execute-change-set --change-set-name {CHANGE_SET}", registro.decode())
        self.assertIn("wait stack-create-complete --stack-name entrelinhas-dev", registro.decode())

    def test_recusa_nome_de_banco_invalido(self):
        resultado = self.executar(BANCO="x; DROP DATABASE entrelinhas")
        self.assertEqual(resultado.returncode, 2)
        self.assertFalse(self.registro.exists())


if __name__ == "__main__":
    unittest.main()
