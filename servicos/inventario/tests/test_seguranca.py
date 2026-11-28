"""Testes de segurança do serviço de Inventário: token, permissões e entrada."""
from datetime import datetime, timedelta, timezone

import jwt

from app import config
from tests.conftest import cabecalho

ATIVO = {"patrimonio": "PAT-1", "tipo": "computador", "descricao": "Desktop", "setor": "TI"}


def token_com(chave, algoritmo="HS256", expira_em=timedelta(hours=1), perfil="admin"):
    agora = datetime.now(timezone.utc)
    dados = {"sub": "1", "iss": config.JWT_EMISSOR, "iat": agora - timedelta(hours=3), "exp": agora + expira_em}
    if perfil:
        dados["perfil"] = perfil
    return {"Authorization": "Bearer " + jwt.encode(dados, chave, algorithm=algoritmo)}


# ---------- autenticação ----------

def test_rotas_exigem_login(cliente):
    for metodo, rota in [("get", "/ativos"), ("get", "/ativos/1"), ("post", "/ativos")]:
        assert getattr(cliente, metodo)(rota).status_code == 401, rota


def test_token_valido_do_servico_de_usuarios_e_aceito(cliente):
    assert cliente.get("/ativos", headers=cabecalho("solicitante")).status_code == 200


def test_token_adulterado(cliente):
    h = {"Authorization": cabecalho()["Authorization"] + "x"}
    assert cliente.get("/ativos", headers=h).status_code == 401


def test_token_assinado_com_outro_segredo(cliente):
    h = token_com("segredo-de-outra-pessoa-com-mais-de-32-caracteres")
    assert cliente.get("/ativos", headers=h).status_code == 401


def test_token_sem_assinatura_alg_none(cliente):
    assert cliente.get("/ativos", headers=token_com(None, algoritmo="none")).status_code == 401


def test_token_expirado(cliente):
    assert cliente.get("/ativos", headers=token_com(config.JWT_SEGREDO, expira_em=timedelta(hours=-2))).status_code == 401


def test_token_sem_perfil_e_recusado(cliente):
    assert cliente.get("/ativos", headers=token_com(config.JWT_SEGREDO, perfil=None)).status_code == 401


# ---------- permissões ----------

def test_solicitante_nao_cadastra_ativo(cliente):
    assert cliente.post("/ativos", headers=cabecalho("solicitante"), json=ATIVO).status_code == 403


def test_tecnico_e_admin_cadastram_ativo(cliente):
    assert cliente.post("/ativos", headers=cabecalho("tecnico"), json=ATIVO).status_code == 201
    assert cliente.post("/ativos", headers=cabecalho("admin"), json={**ATIVO, "patrimonio": "PAT-2"}).status_code == 201


def test_solicitante_pode_listar_e_consultar(cliente):
    cliente.post("/ativos", headers=cabecalho("tecnico"), json=ATIVO)
    assert len(cliente.get("/ativos", headers=cabecalho("solicitante")).json()) == 1
    assert cliente.get("/ativos/1", headers=cabecalho("solicitante")).status_code == 200


def test_ativo_inexistente(cliente):
    assert cliente.get("/ativos/999", headers=cabecalho()).status_code == 404


# ---------- entrada e respostas ----------

def test_patrimonio_duplicado(cliente):
    cliente.post("/ativos", headers=cabecalho(), json=ATIVO)
    assert cliente.post("/ativos", headers=cabecalho(), json=ATIVO).status_code == 422


def test_patrimonio_com_caracteres_invalidos(cliente):
    assert cliente.post("/ativos", headers=cabecalho(), json={**ATIVO, "patrimonio": "PAT 1; DROP"}).status_code == 422


def test_campo_extra_e_recusado(cliente):
    assert cliente.post("/ativos", headers=cabecalho(), json={**ATIVO, "id": 99}).status_code == 422


def test_requisicao_grande_demais(cliente):
    corpo = '{"descricao": "' + "x" * 70000 + '"}'
    r = cliente.post("/ativos", headers={**cabecalho(), "Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
