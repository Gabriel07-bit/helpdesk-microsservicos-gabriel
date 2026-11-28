"""Testes de segurança do serviço de Usuários: login, tokens, permissões e entrada."""
from datetime import datetime, timedelta, timezone

import jwt

from app import config
from tests.conftest import SENHA


def token_falso(usuario_id, chave, algoritmo="HS256", expira_em=timedelta(hours=1)):
    agora = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(usuario_id), "perfil": "admin", "iss": config.JWT_EMISSOR,
                       "iat": agora - timedelta(hours=3), "exp": agora + expira_em}, chave, algorithm=algoritmo)


# ---------- autenticação ----------

def test_rotas_exigem_login(cliente, contas):
    for metodo, rota in [("get", "/usuarios"), ("get", "/usuarios/1"), ("get", "/auth/eu"), ("post", "/usuarios")]:
        assert getattr(cliente, metodo)(rota).status_code == 401, rota


def test_login_funciona_e_devolve_token(cliente, contas):
    r = cliente.post("/auth/login", json={"email": "ana@x.com", "senha": SENHA})
    assert r.status_code == 200 and r.json()["token_type"] == "bearer"


def test_login_com_senha_errada(cliente, contas):
    r = cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "errada123"})
    assert r.status_code == 401 and r.json()["detail"] == "E-mail ou senha inválidos."


def test_login_com_email_inexistente_tem_a_mesma_mensagem(cliente, contas):
    r = cliente.post("/auth/login", json={"email": "ninguem@x.com", "senha": "errada123"})
    assert r.status_code == 401 and r.json()["detail"] == "E-mail ou senha inválidos."


def test_bloqueio_apos_varias_senhas_erradas(cliente, contas):
    for _ in range(config.LOGIN_MAX_FALHAS):
        cliente.post("/auth/login", json={"email": "ana@x.com", "senha": "errada123"})
    assert cliente.post("/auth/login", json={"email": "ana@x.com", "senha": SENHA}).status_code == 429


def test_token_adulterado(cliente, contas):
    h = contas["ana"]["headers"]["Authorization"] + "x"
    assert cliente.get("/auth/eu", headers={"Authorization": h}).status_code == 401


def test_token_assinado_com_outro_segredo(cliente, contas):
    falso = token_falso(contas["admin"]["id"], "segredo-de-outra-pessoa-com-mais-de-32-caracteres")
    assert cliente.get("/auth/eu", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_token_sem_assinatura_alg_none(cliente, contas):
    falso = token_falso(contas["admin"]["id"], None, algoritmo="none")
    assert cliente.get("/auth/eu", headers={"Authorization": f"Bearer {falso}"}).status_code == 401


def test_token_expirado(cliente, contas):
    vencido = token_falso(contas["ana"]["id"], config.JWT_SEGREDO, expira_em=timedelta(hours=-2))
    assert cliente.get("/auth/eu", headers={"Authorization": f"Bearer {vencido}"}).status_code == 401


def test_token_de_usuario_que_nao_existe(cliente, contas):
    valido_mas_sem_dono = token_falso(9999, config.JWT_SEGREDO)
    assert cliente.get("/auth/eu", headers={"Authorization": f"Bearer {valido_mas_sem_dono}"}).status_code == 401


def test_senha_guardada_com_hash(sessao, contas):
    from app.usuarios.modelos import Usuario
    with sessao() as db:
        u = db.query(Usuario).filter_by(email="ana@x.com").one()
        assert SENHA not in u.senha_hash and u.senha_hash.startswith("scrypt$")


def test_senha_fraca_e_recusada(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"],
                     json={"nome": "Eva", "email": "eva@x.com", "perfil": "solicitante", "senha": "abcdefgh"})
    assert r.status_code == 422


# ---------- permissões ----------

def test_solicitante_nao_cria_usuario(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["ana"]["headers"],
                     json={"nome": "Eva", "email": "eva@x.com", "perfil": "admin", "senha": "Forte1234"})
    assert r.status_code == 403


def test_admin_cria_usuario(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"],
                     json={"nome": "Eva", "email": "eva@x.com", "perfil": "solicitante", "senha": "Forte1234"})
    assert r.status_code == 201 and "senha" not in r.json() and "senha_hash" not in r.json()


def test_lista_publica_nao_mostra_email(cliente, contas):
    usuarios = cliente.get("/usuarios", headers=contas["ana"]["headers"]).json()
    assert usuarios and all("email" not in u for u in usuarios)


def test_email_duplicado_e_recusado(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"],
                     json={"nome": "Outra Ana", "email": "ana@x.com", "perfil": "solicitante", "senha": "Forte1234"})
    assert r.status_code == 422


# ---------- entrada e respostas ----------

def test_campo_extra_no_cadastro_e_recusado(cliente, contas):
    r = cliente.post("/usuarios", headers=contas["admin"]["headers"],
                     json={"nome": "Eva", "email": "eva@x.com", "perfil": "solicitante", "senha": "Forte1234", "ativo": True})
    assert r.status_code == 422


def test_requisicao_grande_demais(cliente):
    corpo = '{"email": "' + "x" * 70000 + '"}'
    r = cliente.post("/auth/login", headers={"Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
