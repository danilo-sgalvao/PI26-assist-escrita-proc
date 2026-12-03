"""Rotas da escrita processual, compartilhadas pelas Lambdas de ingestão e consulta."""
import base64
import binascii
import hashlib
import json
import logging
import os
import re
import uuid
from datetime import UTC, datetime
from difflib import SequenceMatcher

import boto3

from comum import banco, resposta

log = logging.getLogger(__name__)
MAX_BYTES = 100_000
ETAPAS =("PLANEJAR", "ESCREVER", "REVISAR", "REESCREVER")
GENEROS = ("ARTIGO_DE_OPINIAO", "CARTA_ARGUMENTATIVA", "CONTO", "CRONICA", "RELATO", "RESENHA", "OUTRO")


class Erro(Exception):
    def __init__(self, status, mensagem, codigo=None):
        super().__init__(mensagem)
        self.status, self.mensagem, self.codigo = status, mensagem, codigo


def identificador(value):
    try:
        return str(uuid.UUID(value))
    except (TypeError, ValueError, AttributeError):
        raise Erro(404, "Recurso não encontrado.") from None


def corpo(event):
    raw = event.get("body") or ""
    if not isinstance(raw, str):
        raise Erro(400, "Requisição inválida.")
    try:
        data = base64.b64decode(raw, validate=True) if event.get("isBase64Encoded") else raw.encode("utf-8")
        if len(data) > MAX_BYTES:
            raise Erro(413, "Corpo excede o limite permitido.")
        result = json.loads(data)
    except (UnicodeError, ValueError, binascii.Error):
        raise Erro(400, "JSON inválido.") from None
    if not isinstance(result, dict):
        raise Erro(400, "Informe um objeto JSON.")
    return result


def campo(data, name, *, required=True, max_length=100_000):
    value = data.get(name, "")
    if not isinstance(value, str) or len(value) > max_length or (required and not value.strip()):
        raise Erro(400, f"Campo {name} inválido.")
    return value


def perfil(claims):
    groups = claims.get("cognito:groups") or ""
    if isinstance(groups, str):
        groups = groups.strip("[]").replace("'", "").split(",")
    return "PROFESSOR" if "professores" in [str(g).strip() for g in groups] else "ESTUDANTE"


def usuario(conn, claims):
    sub = claims.get("sub")
    if not isinstance(sub, str) or not sub:
        raise Erro(401, "Autenticação necessária.")
    email = claims.get("email", "").lower().strip()
    if not email:
        raise Erro(403, "O token precisa conter o e-mail do usuário.")
    role = perfil(claims)
    nome = str(claims.get("name") or email.split("@")[0])[:200]
    conn.execute("INSERT INTO usuarios (sub,email,nome,perfil) VALUES (%s,%s,%s,%s) "
                 "ON CONFLICT (sub) DO UPDATE SET email=EXCLUDED.email, nome=EXCLUDED.nome, perfil=EXCLUDED.perfil",
                 (sub, email, nome, role))
    if role == "ESTUDANTE":
        conn.execute("UPDATE matriculas SET estudante_sub=%s WHERE email=%s AND estudante_sub IS NULL", (sub, email))
    row = conn.execute("SELECT termo_aceito_em FROM usuarios WHERE sub=%s", (sub,)).fetchone()
    return {"sub": sub, "email": email, "nome": nome, "perfil": role,
            "termo_aceito_em": row[0].isoformat() if row and row[0] else None}


def exigir(user, role=None, termo=False):
    if role and user["perfil"] != role:
        raise Erro(403, "Perfil sem permissão para esta operação.")
    if termo and not user["termo_aceito_em"]:
        raise Erro(403, "Aceite o termo de ciência para escrever.", "TERMO_PENDENTE")


def atividade(conn, user, id_atividade):
    aid = identificador(id_atividade)
    if user["perfil"] == "PROFESSOR":
        row = conn.execute("SELECT id,turma_id,titulo,tema,genero,descricao,orientacoes,criterios_avaliacao,prazo,aceita_apos_prazo "
                           "FROM atividades WHERE id=%s AND professor_sub=%s", (aid, user["sub"])).fetchone()
    else:
        row = conn.execute("SELECT a.id,a.turma_id,a.titulo,a.tema,a.genero,a.descricao,a.orientacoes,a.criterios_avaliacao,a.prazo,a.aceita_apos_prazo "
                           "FROM atividades a JOIN matriculas m ON m.turma_id=a.turma_id "
                           "WHERE a.id=%s AND m.estudante_sub=%s AND m.consentimento_responsavel", (aid, user["sub"])).fetchone()
    if not row:
        raise Erro(404, "Atividade não encontrada.")
    keys = ("id", "turma_id", "titulo", "tema", "genero", "descricao", "orientacoes", "criterios_avaliacao", "prazo", "aceita_apos_prazo")
    return {k: v.isoformat() if isinstance(v, datetime) else str(v) if isinstance(v, uuid.UUID) else v
            for k, v in zip(keys, row, strict=True)}


def producao(conn, user, id_producao, *, lock=False):
    pid = identificador(id_producao)
    sql = ("SELECT p.id,p.atividade_id,p.estudante_sub,p.etapa_atual,p.status,p.versao_final,p.atrasada "
           "FROM producoes p JOIN atividades a ON a.id=p.atividade_id WHERE p.id=%s AND "
           "(p.estudante_sub=%s OR (a.professor_sub=%s AND %s='PROFESSOR'))")
    if lock:
        sql += " FOR UPDATE OF p"
    row = conn.execute(sql, (pid, user["sub"], user["sub"], user["perfil"])).fetchone()
    if not row:
        raise Erro(404, "Produção não encontrada.")
    keys = ("id", "atividade_id", "estudante_sub", "etapa_atual", "status", "versao_final", "atrasada")
    return {k: str(v) if isinstance(v, uuid.UUID) else v for k, v in zip(keys, row, strict=True)}


def editar(user, prod):
    exigir(user, "ESTUDANTE", termo=True)
    if prod["estudante_sub"] != user["sub"]:
        raise Erro(404, "Produção não encontrada.")
    if prod["status"] == "SUBMETIDA":
        raise Erro(409, "Produção já submetida.")


def palavras(texto):
    return re.findall(r"\w+|[^\w\s]", texto, re.UNICODE)


def operacoes(antes, depois):
    """Mesma comparação por palavra/pontuação para indicadores e visualização."""
    a, b = palavras(antes), palavras(depois)
    return a, b, SequenceMatcher(None, a, b).get_opcodes()


def diferenca(antes, depois):
    a, b, changes = operacoes(antes, depois)
    return sum(max(sum(token.isalnum() for token in a[i1:i2]),
                   sum(token.isalnum() for token in b[j1:j2]))
               for tag, i1, i2, j1, j2 in changes if tag != "equal")


def trechos_comparacao(antes, depois):
    a, b, changes = operacoes(antes, depois)
    parts = []
    for tag, i1, i2, j1, j2 in changes:
        if tag in ("equal", "delete", "replace") and i1 != i2:
            parts.append({"tipo": "IGUAL" if tag == "equal" else "REMOVIDO", "texto": " ".join(a[i1:i2])})
        if tag in ("insert", "replace") and j1 != j2:
            parts.append({"tipo": "INSERIDO", "texto": " ".join(b[j1:j2])})
    return parts


def s3():
    return boto3.client("s3")


def conteudo_s3(pid, version):
    obj = s3().get_object(Bucket=os.environ["BUCKET_REDACOES"], Key=f"producoes/{pid}/conteudo.json", VersionId=version)
    with obj["Body"] as body:
        raw = body.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise Erro(503, "Versão armazenada excede o limite.")
    return json.loads(raw)


def ultima(conn, pid):
    return conn.execute("SELECT numero,tipo,etapa,versao_s3,sha256,qtd_palavras,palavras_alteradas,criada_em "
                        "FROM versoes WHERE producao_id=%s ORDER BY numero DESC LIMIT 1", (pid,)).fetchone()


def serializar_versao(row):
    return {"numero": row[0], "tipo": row[1], "etapa": row[2], "qtd_palavras": row[5],
            "palavras_alteradas": row[6], "criada_em": row[7].isoformat()}


def salvar(conn, prod, data, tipo):
    planejamento = campo(data, "planejamento", required=False)
    texto = campo(data, "texto", required=False)
    if tipo not in ("AUTOMATICA", "MARCADA"):
        raise Erro(400, "Tipo de versão inválido.")
    payload = json.dumps({"planejamento": planejamento, "texto": texto}, ensure_ascii=False).encode("utf-8")
    if len(payload) > MAX_BYTES:
        raise Erro(413, "Conteúdo excede o limite permitido.")
    digest = hashlib.sha256(payload).hexdigest()
    previous = ultima(conn, prod["id"])
    if previous and previous[4] == digest and tipo == "AUTOMATICA":
        return serializar_versao(previous)
    anterior = conteudo_s3(prod["id"], previous[3]) if previous else {"planejamento": "", "texto": ""}
    changed = diferenca(anterior["planejamento"] + " " + anterior["texto"], planejamento + " " + texto)
    key = f"producoes/{prod['id']}/conteudo.json"
    result = s3().put_object(Bucket=os.environ["BUCKET_REDACOES"], Key=key, Body=payload,
                             ContentType="application/json; charset=utf-8")
    version = result.get("VersionId")
    if not version or version == "null":
        raise Erro(503, "O bucket precisa estar versionado.")
    number = (previous[0] if previous else 0) + 1
    row = conn.execute("INSERT INTO versoes (producao_id,numero,tipo,etapa,versao_s3,sha256,qtd_palavras,palavras_alteradas) "
                       "VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING criada_em",
                       (prod["id"], number, tipo, prod["etapa_atual"], version, digest,
                        len(re.findall(r"\S+", texto)), changed)).fetchone()
    return {"numero": number, "tipo": tipo, "etapa": prod["etapa_atual"],
            "qtd_palavras": len(re.findall(r"\S+", texto)), "palavras_alteradas": changed,
            "criada_em": row[0].isoformat()}


def executar(event):
    claims = (event.get("requestContext", {}).get("authorizer") or {}).get("claims") or {}
    method = event.get("httpMethod", "GET")
    path = event.get("resource") or re.sub(r"^/v1", "", event.get("path", ""))
    params = event.get("pathParameters") or {}
    query = event.get("queryStringParameters") or {}
    with banco() as conn:
        user = usuario(conn, claims)
        if path == "/eu":
            return user
        if path == "/eu/termo" and method == "POST":
            exigir(user, "ESTUDANTE")
            conn.execute("UPDATE usuarios SET termo_aceito_em=COALESCE(termo_aceito_em,now()) WHERE sub=%s", (user["sub"],))
            return {"aceito": True}
        if path == "/turmas":
            exigir(user, "PROFESSOR")
            if method == "POST":
                name = campo(corpo(event), "nome", max_length=200).strip()
                tid = str(uuid.uuid4())
                conn.execute("INSERT INTO turmas (id,professor_sub,nome) VALUES (%s,%s,%s)", (tid, user["sub"], name))
                return {"id": tid, "nome": name}
            rows = conn.execute("SELECT id,nome FROM turmas WHERE professor_sub=%s ORDER BY nome", (user["sub"],)).fetchall()
            return [{"id": str(r[0]), "nome": r[1]} for r in rows]
        if path == "/turmas/{id}/estudantes":
            exigir(user, "PROFESSOR")
            tid = identificador(params.get("id"))
            if not conn.execute("SELECT 1 FROM turmas WHERE id=%s AND professor_sub=%s", (tid, user["sub"])).fetchone():
                raise Erro(404, "Turma não encontrada.")
            if method == "POST":
                data = corpo(event)
                email = campo(data, "email", max_length=320).strip().lower()
                if "@" not in email or data.get("consentimento_responsavel") is not True:
                    raise Erro(400, "E-mail e consentimento do responsável são necessários.")
                conn.execute("INSERT INTO matriculas (turma_id,email,estudante_sub,consentimento_responsavel) "
                             "VALUES (%s,%s,(SELECT sub FROM usuarios WHERE email=%s AND perfil='ESTUDANTE'),true) "
                             "ON CONFLICT (turma_id,email) DO UPDATE SET consentimento_responsavel=true",
                             (tid, email, email))
                return {"email": email}
            rows = conn.execute("SELECT email FROM matriculas WHERE turma_id=%s ORDER BY email", (tid,)).fetchall()
            return [{"email": r[0]} for r in rows]
        if path == "/atividades":
            if method == "POST":
                exigir(user, "PROFESSOR")
                data = corpo(event)
                tid = identificador(data.get("turma_id"))
                if not conn.execute("SELECT 1 FROM turmas WHERE id=%s AND professor_sub=%s", (tid, user["sub"])).fetchone():
                    raise Erro(404, "Turma não encontrada.")
                genre = campo(data, "genero", max_length=60)
                if genre not in GENEROS:
                    raise Erro(400, "Gênero inválido.")
                try:
                    prazo = datetime.fromisoformat(campo(data, "prazo").replace("Z", "+00:00"))
                    if prazo.tzinfo is None:
                        raise ValueError
                except ValueError:
                    raise Erro(400, "Prazo inválido.") from None
                aid = str(uuid.uuid4())
                values = [campo(data, k, required=k in ("titulo", "tema"), max_length=5000)
                          for k in ("titulo", "tema", "descricao", "orientacoes", "criterios_avaliacao")]
                conn.execute("INSERT INTO atividades (id,turma_id,professor_sub,titulo,tema,genero,descricao,orientacoes,criterios_avaliacao,prazo,aceita_apos_prazo) "
                             "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                             (aid, tid, user["sub"], values[0], values[1], genre, *values[2:], prazo,
                              data.get("aceita_apos_prazo", True) is True))
                return {"id": aid}
            if user["perfil"] == "PROFESSOR":
                rows = conn.execute("SELECT id FROM atividades WHERE professor_sub=%s ORDER BY criada_em DESC", (user["sub"],)).fetchall()
            else:
                rows = conn.execute("SELECT DISTINCT a.id FROM atividades a JOIN matriculas m ON m.turma_id=a.turma_id "
                                    "WHERE m.estudante_sub=%s AND m.consentimento_responsavel ORDER BY a.id", (user["sub"],)).fetchall()
            return [atividade(conn, user, str(r[0])) for r in rows]
        if path == "/atividades/{id}":
            return atividade(conn, user, params.get("id"))
        if path == "/atividades/{id}/producoes" and method == "POST":
            exigir(user, "ESTUDANTE", termo=True)
            act = atividade(conn, user, params.get("id"))
            existente = conn.execute("SELECT id FROM producoes WHERE atividade_id=%s AND estudante_sub=%s",
                                    (act["id"], user["sub"])).fetchone()
            if existente:
                return {"id": str(existente[0]), "atividade_id": act["id"]}
            if datetime.now(UTC) > datetime.fromisoformat(act["prazo"]) and not act["aceita_apos_prazo"]:
                raise Erro(409, "O prazo desta atividade terminou.")
            pid = str(uuid.uuid4())
            row = conn.execute("INSERT INTO producoes (id,atividade_id,estudante_sub) VALUES (%s,%s,%s) "
                               "ON CONFLICT (atividade_id,estudante_sub) DO NOTHING RETURNING id",
                               (pid, act["id"], user["sub"])).fetchone()
            if not row:
                row = conn.execute("SELECT id FROM producoes WHERE atividade_id=%s AND estudante_sub=%s",
                                   (act["id"], user["sub"])).fetchone()
            return {"id": str(row[0]), "atividade_id": act["id"]}
        if path == "/atividades/{id}/acompanhamento":
            exigir(user, "PROFESSOR")
            act = atividade(conn, user, params.get("id"))
            rows = conn.execute("SELECT p.id,coalesce(u.nome,m.email),p.status,p.etapa_atual,p.submetida_em "
                                "FROM matriculas m JOIN atividades a ON a.turma_id=m.turma_id "
                                "LEFT JOIN usuarios u ON u.sub=m.estudante_sub "
                                "LEFT JOIN producoes p ON p.atividade_id=a.id AND p.estudante_sub=m.estudante_sub "
                                "WHERE a.id=%s ORDER BY coalesce(u.nome,m.email)", (act["id"],)).fetchall()
            return [{"id": str(r[0]) if r[0] else None, "nome": r[1],
                     "status": r[2] or "NAO_INICIADA", "etapa_atual": r[3],
                     "submetida_em": r[4].isoformat() if r[4] else None} for r in rows]
        return executar_producao(conn, user, path, params, query, method, event)


def executar_producao(conn, user, path, params, query, method, event):
    pid = params.get("id")
    if not path.startswith("/producoes/{id}"):
        raise Erro(404, "Rota não encontrada.")
    write = method == "POST"
    prod = producao(conn, user, pid, lock=write)
    if write:
        editar(user, prod)
        act = atividade(conn, user, prod["atividade_id"])
        if datetime.now(UTC) > datetime.fromisoformat(act["prazo"]) and not act["aceita_apos_prazo"]:
            raise Erro(409, "O prazo desta atividade terminou.")
    if path == "/producoes/{id}":
        last = ultima(conn, prod["id"])
        return {**prod, "conteudo": conteudo_s3(prod["id"], last[3]) if last else {"planejamento": "", "texto": ""},
                "ultima_versao": serializar_versao(last) if last else None}
    if path == "/producoes/{id}/versoes":
        if write:
            data = corpo(event)
            return salvar(conn, prod, data, data.get("tipo", "AUTOMATICA"))
        etapa, tipo = query.get("etapa") or "", query.get("tipo") or ""
        rows = conn.execute("SELECT numero,tipo,etapa,versao_s3,sha256,qtd_palavras,palavras_alteradas,criada_em "
                            "FROM versoes WHERE producao_id=%s AND (%s='' OR etapa=%s) "
                            "AND (%s='' OR tipo=%s) ORDER BY numero DESC",
                            (prod["id"], etapa, etapa, tipo, tipo)).fetchall()
        return [serializar_versao(r) for r in rows]
    if path == "/producoes/{id}/versoes/{numero}":
        try:
            number = int(params.get("numero"))
        except (TypeError, ValueError):
            raise Erro(404, "Versão não encontrada.") from None
        row = conn.execute("SELECT numero,tipo,etapa,versao_s3,sha256,qtd_palavras,palavras_alteradas,criada_em "
                           "FROM versoes WHERE producao_id=%s AND numero=%s", (prod["id"], number)).fetchone()
        if not row:
            raise Erro(404, "Versão não encontrada.")
        return {**serializar_versao(row), "conteudo": conteudo_s3(prod["id"], row[3])}
    if path == "/producoes/{id}/etapa":
        data = corpo(event)
        to = data.get("para")
        current = ETAPAS.index(prod["etapa_atual"])
        if to not in ETAPAS or abs(ETAPAS.index(to) - current) != 1:
            raise Erro(400, "Avance ou volte uma etapa por vez.")
        version = salvar(conn, prod, data, "MARCADA")
        conn.execute("INSERT INTO transicoes_etapa (id,producao_id,de_etapa,para_etapa,versao_numero) VALUES (%s,%s,%s,%s,%s)",
                     (str(uuid.uuid4()), prod["id"], prod["etapa_atual"], to, version["numero"]))
        conn.execute("UPDATE producoes SET etapa_atual=%s WHERE id=%s", (to, prod["id"]))
        return {"etapa_atual": to, "versao": version}
    if path == "/producoes/{id}/submissao":
        if prod["etapa_atual"] != "REESCREVER":
            raise Erro(409, "Conclua as etapas antes de submeter.")
        act = atividade(conn, user, prod["atividade_id"])
        late = datetime.now(UTC) > datetime.fromisoformat(act["prazo"])
        if late and not act["aceita_apos_prazo"]:
            raise Erro(409, "O prazo desta atividade terminou.")
        data = corpo(event)
        if not campo(data, "texto").strip():
            raise Erro(400, "Informe o texto final.")
        version = salvar(conn, prod, data, "MARCADA")
        conn.execute("UPDATE producoes SET status='SUBMETIDA',versao_final=%s,atrasada=%s,submetida_em=now() WHERE id=%s",
                     (version["numero"], late, prod["id"]))
        return {"status": "SUBMETIDA", "versao_final": version["numero"], "atrasada": late}
    if path == "/producoes/{id}/comparacao":
        rows = conn.execute("SELECT numero,versao_s3 FROM versoes WHERE producao_id=%s AND tipo='MARCADA' ORDER BY numero", (prod["id"],)).fetchall()
        if not rows:
            raise Erro(404, "Nenhuma versão marcada para comparar.")
        try:
            before = int(query.get("de") or rows[0][0])
            after = int(query.get("para") or (prod["versao_final"] or rows[-1][0]))
        except (TypeError, ValueError):
            raise Erro(400, "Número de versão inválido.") from None
        versions = conn.execute("SELECT numero,versao_s3 FROM versoes WHERE producao_id=%s AND numero IN (%s,%s)",
                                (prod["id"], before, after)).fetchall()
        found = {r[0]: r[1] for r in versions}
        if before not in found or after not in found:
            raise Erro(404, "Versão não encontrada.")
        a = conteudo_s3(prod["id"], found[before])["texto"]
        b = conteudo_s3(prod["id"], found[after])["texto"]
        return {"de": before, "para": after, "trechos": trechos_comparacao(a, b)}
    if path == "/producoes/{id}/colagens":
        if write:
            text = campo(corpo(event), "trecho")
            cid = str(uuid.uuid4())
            conn.execute("INSERT INTO colagens (id,producao_id,etapa,trecho,qtd_caracteres) VALUES (%s,%s,%s,%s,%s)",
                         (cid, prod["id"], prod["etapa_atual"], text, len(text)))
            return {"id": cid}
        rows = conn.execute("SELECT id,etapa,qtd_caracteres,ocorrida_em FROM colagens WHERE producao_id=%s ORDER BY ocorrida_em DESC", (prod["id"],)).fetchall()
        return [{"id": str(r[0]), "etapa": r[1], "qtd_caracteres": r[2], "ocorrida_em": r[3].isoformat()} for r in rows]
    if path == "/producoes/{id}/apoios":
        if not write:
            conn.execute("UPDATE interacoes SET status='INDISPONIVEL' WHERE producao_id=%s "
                         "AND status='PROCESSANDO' AND criada_em < now() - interval '30 minutes'", (prod["id"],))
        if write:
            data = corpo(event)
            message = campo(data, "mensagem", max_length=2000)
            selected = campo(data, "trecho_selecionado", required=False, max_length=5000)
            version = salvar(conn, prod, data, "AUTOMATICA")
            iid = str(uuid.uuid4())
            conn.execute("INSERT INTO interacoes (id,producao_id,versao_numero,etapa,status) VALUES (%s,%s,%s,%s,'PROCESSANDO')",
                         (iid, prod["id"], version["numero"], prod["etapa_atual"]))
            s3().put_object(Bucket=os.environ["BUCKET_REDACOES"], Key=f"pedidos/{prod['id']}/{iid}.json",
                            Body=json.dumps({"mensagem": message, "trecho_selecionado": selected,
                                             "versao_numero": version["numero"], "versao_s3":
                                             conn.execute("SELECT versao_s3 FROM versoes WHERE producao_id=%s AND numero=%s",
                                                          (prod["id"], version["numero"])).fetchone()[0]}).encode("utf-8"),
                            ContentType="application/json")
            return {"id_interacao": iid, "status": "PROCESSANDO"}
        rows = conn.execute("SELECT id,status,etapa,categoria,recusa,bloqueada,criada_em,versao_numero FROM interacoes "
                            "WHERE producao_id=%s ORDER BY criada_em DESC", (prod["id"],)).fetchall()
        return [interacao_dados(r, prod["id"]) for r in rows]
    if path == "/producoes/{id}/apoios/{id_interacao}":
        iid = identificador(params.get("id_interacao"))
        row = conn.execute("SELECT id,status,etapa,categoria,recusa,bloqueada,criada_em,versao_numero FROM interacoes "
                           "WHERE producao_id=%s AND id=%s", (prod["id"], iid)).fetchone()
        if not row:
            raise Erro(404, "Apoio não encontrado.")
        return interacao_dados(row, prod["id"])
    if path == "/producoes/{id}/indicadores":
        versions = conn.execute("SELECT etapa,count(*),sum(palavras_alteradas) FROM versoes WHERE producao_id=%s GROUP BY etapa", (prod["id"],)).fetchall()
        pastes = conn.execute("SELECT etapa,count(*) FROM colagens WHERE producao_id=%s GROUP BY etapa", (prod["id"],)).fetchall()
        supports = conn.execute("SELECT etapa,coalesce(categoria,'PENDENTE'),count(*) FROM interacoes WHERE producao_id=%s GROUP BY etapa,categoria", (prod["id"],)).fetchall()
        times = conn.execute("SELECT criada_em,submetida_em FROM producoes WHERE id=%s", (prod["id"],)).fetchone()
        changes = conn.execute("SELECT para_etapa,ocorrida_em FROM transicoes_etapa WHERE producao_id=%s ORDER BY ocorrida_em", (prod["id"],)).fetchall()
        elapsed = {stage: 0 for stage in ETAPAS}
        stage, start = "PLANEJAR", times[0]
        for next_stage, instant in changes:
            elapsed[stage] += max(0, int((instant - start).total_seconds()))
            stage, start = next_stage, instant
        elapsed[stage] += max(0, int(((times[1] or datetime.now(UTC)) - start).total_seconds()))
        return {"tempo_por_etapa_segundos": elapsed, "versoes": [{"etapa": r[0], "total": r[1], "palavras_alteradas": r[2]} for r in versions],
                "colagens": [{"etapa": r[0], "total": r[1]} for r in pastes],
                "apoios": [{"etapa": r[0], "categoria": r[1], "total": r[2]} for r in supports]}
    raise Erro(404, "Rota não encontrada.")


def interacao_dados(row, pid):
    result = {"id_interacao": str(row[0]), "status": row[1], "etapa": row[2], "categoria": row[3],
              "recusa": row[4], "bloqueada": row[5], "criada_em": row[6].isoformat(),
              "versao_numero": row[7], "orientacoes": []}
    if row[1] == "CONCLUIDA":
        item = boto3.resource("dynamodb").Table(os.environ["TABELA_INTERACOES"]).get_item(
            Key={"id_producao": pid, "id_interacao": str(row[0])}, ConsistentRead=True).get("Item")
        result["orientacoes"] = item.get("orientacoes", []) if item else []
    return result


def handler(event):
    try:
        data = executar(event)
        resource, method = event.get("resource"), event.get("httpMethod")
        status = 202 if resource == "/producoes/{id}/apoios" and method == "POST" else 201 if resource == "/producoes/{id}/versoes" and method == "POST" else 200
        return resposta(status, data)
    except Erro as error:
        data = {"mensagem": error.mensagem}
        if error.codigo:
            data["codigo"] = error.codigo
        return resposta(error.status, data)
    except Exception as falha:  # noqa: BLE001 - não expõe detalhes de falhas de armazenamento ao cliente
        # DEF-003: registra só o tipo e o código SQLSTATE. A mensagem e o traceback podem trazer e-mail,
        # texto do aluno ou valores de chave (RNF01), por isso ficam fora do log.
        log.error("Falha inesperada em %s %s: %s (sqlstate=%s)", event.get("httpMethod"), event.get("resource"),
                  type(falha).__name__, getattr(falha, "sqlstate", None))
        return resposta(503, {"mensagem": "Serviço temporariamente indisponível."})
