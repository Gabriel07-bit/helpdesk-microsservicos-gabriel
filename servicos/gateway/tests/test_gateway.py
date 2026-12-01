"""Testes do API Gateway: roteamento, repasse do token, falhas e segurança."""
import httpx

ROTAS = [
    ("post", "/auth/login", "usuarios"), ("get", "/usuarios", "usuarios"),
    ("get", "/ativos", "inventario"), ("get", "/chamados", "chamados"),
    ("get", "/chamados/painel", "chamados"), ("get", "/notificacoes", "notificacoes"),
]


def test_saude_agrega_o_estado_dos_servicos(cliente, servicos):
    r = cliente.get("/saude").json()
    assert r["status"] == "ok"
    assert r["servicos"] == {"usuarios": "ok", "inventario": "ok", "chamados": "ok", "notificacoes": "ok"}


def test_saude_mostra_servico_fora_do_ar(cliente, servicos):
    def responder(req):
        if req.url.host == "inventario":
            raise httpx.ConnectError("fora do ar")
        return httpx.Response(200, json={"status": "ok"})
    servicos.responder = responder
    r = cliente.get("/saude").json()
    assert r["status"] == "degradado"
    assert r["servicos"]["inventario"] == "fora_do_ar" and r["servicos"]["usuarios"] == "ok"


def test_cada_rota_vai_para_o_servico_certo(cliente, servicos):
    for metodo, rota, destino in ROTAS:
        servicos.recebidas.clear()
        assert getattr(cliente, metodo)(rota).status_code == 200
        assert servicos.recebidas[0].url.host == destino, rota
        assert servicos.recebidas[0].url.path == rota


def test_repassa_o_token_e_os_parametros(cliente, servicos):
    cliente.get("/chamados?status=aberto", headers={"Authorization": "Bearer abc"})
    enviada = servicos.recebidas[0]
    assert enviada.headers["authorization"] == "Bearer abc"
    assert enviada.url.params["status"] == "aberto"


def test_nao_repassa_cookies(cliente, servicos):
    cliente.get("/chamados", headers={"Cookie": "sessao=segredo"})
    assert "cookie" not in servicos.recebidas[0].headers


def test_devolve_o_status_e_o_aviso_de_login_do_servico(cliente, servicos):
    servicos.responder = lambda req: httpx.Response(401, json={"detail": "x"}, headers={"WWW-Authenticate": "Bearer"})
    r = cliente.get("/chamados")
    assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"


def test_devolve_erros_de_validacao_do_servico(cliente, servicos):
    servicos.responder = lambda req: httpx.Response(422, json={"detail": "inválido"})
    assert cliente.post("/chamados", json={}).status_code == 422


def test_servico_fora_do_ar_da_503(cliente, servicos):
    def fora(req):
        raise httpx.ConnectError("fora do ar")
    servicos.responder = fora
    for metodo, rota, _ in ROTAS:
        r = getattr(cliente, metodo)(rota)
        assert r.status_code == 503 and "indisponível" in r.json()["detail"], rota


def test_servico_lento_da_503(cliente, servicos):
    def lento(req):
        raise httpx.ReadTimeout("demorou")
    servicos.responder = lento
    assert cliente.get("/ativos").status_code == 503


def test_rota_desconhecida_nao_chama_ninguem(cliente, servicos):
    for rota in ["/admin", "/docs", "/openapi.json", "/interno/segredo"]:
        assert cliente.get(rota).status_code == 404, rota
    assert servicos.recebidas == []


def test_requisicao_grande_demais(cliente, servicos):
    corpo = '{"titulo": "' + "x" * 70000 + '"}'
    r = cliente.post("/chamados", headers={"Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413 and servicos.recebidas == []


def test_cabecalhos_de_seguranca(cliente, servicos):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
