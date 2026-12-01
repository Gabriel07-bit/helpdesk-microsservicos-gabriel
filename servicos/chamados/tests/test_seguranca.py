"""Testes do serviço de Chamados: token, permissões, regras, repasse de token e falha dos outros serviços."""
from datetime import datetime, timedelta, timezone

import jwt

from app import config
from tests.conftest import ANA, BIA, CARLA, cabecalho, token

ana, bia = cabecalho("solicitante", ANA), cabecalho("solicitante", BIA)
carla = cabecalho("tecnico", CARLA)


def abrir(cliente, h=ana, **extra):
    return cliente.post("/chamados", headers=h, json={"titulo": "Teste", "descricao": "Teste", "prioridade": "baixa", **extra})


def token_com(chave, algoritmo="HS256", expira_em=timedelta(hours=1), perfil="admin"):
    agora = datetime.now(timezone.utc)
    dados = {"sub": "1", "iss": config.JWT_EMISSOR, "iat": agora - timedelta(hours=3), "exp": agora + expira_em}
    if perfil:
        dados["perfil"] = perfil
    return {"Authorization": "Bearer " + jwt.encode(dados, chave, algorithm=algoritmo)}


# ---------- autenticação ----------

def test_rotas_exigem_login(cliente):
    for metodo, rota in [("get", "/chamados"), ("get", "/chamados/1"), ("get", "/chamados/painel"),
                         ("post", "/chamados")]:
        assert getattr(cliente, metodo)(rota).status_code == 401, rota


def test_token_adulterado(cliente):
    h = {"Authorization": ana["Authorization"] + "x"}
    assert cliente.get("/chamados", headers=h).status_code == 401


def test_token_assinado_com_outro_segredo(cliente):
    h = token_com("segredo-de-outra-pessoa-com-mais-de-32-caracteres")
    assert cliente.get("/chamados", headers=h).status_code == 401


def test_token_sem_assinatura_alg_none(cliente):
    assert cliente.get("/chamados", headers=token_com(None, algoritmo="none")).status_code == 401


def test_token_expirado(cliente):
    assert cliente.get("/chamados", headers=token_com(config.JWT_SEGREDO, expira_em=timedelta(hours=-2))).status_code == 401


def test_token_sem_perfil_e_recusado(cliente):
    assert cliente.get("/chamados", headers=token_com(config.JWT_SEGREDO, perfil=None)).status_code == 401


# ---------- permissões ----------

def test_solicitante_nao_ve_chamado_de_outra_pessoa(cliente):
    cid = abrir(cliente, ana).json()["id"]
    assert cliente.get(f"/chamados/{cid}", headers=bia).status_code == 404
    assert cliente.get("/chamados", headers=bia).json() == []
    assert len(cliente.get("/chamados", headers=carla).json()) == 1


def test_solicitante_nao_atribui_nem_resolve(cliente, servicos_ok):
    cid = abrir(cliente, ana).json()["id"]
    assert cliente.patch(f"/chamados/{cid}/atribuir", headers=ana, json={"tecnico_id": CARLA}).status_code == 403
    assert cliente.patch(f"/chamados/{cid}/status", headers=ana, json={"status": "em_atendimento"}).status_code == 403


def test_solicitante_nao_comenta_no_chamado_de_outro(cliente):
    cid = abrir(cliente, ana).json()["id"]
    assert cliente.post(f"/chamados/{cid}/comentarios", headers=bia, json={"texto": "oi"}).status_code == 404


def test_nao_da_para_abrir_chamado_em_nome_de_outro(cliente):
    assert abrir(cliente, ana, solicitante_id=BIA).status_code == 422


def test_nao_da_para_comentar_em_nome_de_outro(cliente):
    cid = abrir(cliente, ana).json()["id"]
    r = cliente.post(f"/chamados/{cid}/comentarios", headers=ana, json={"texto": "oi", "autor_id": CARLA})
    assert r.status_code == 422


def test_painel_do_solicitante_conta_so_os_seus(cliente):
    abrir(cliente, ana)
    abrir(cliente, bia)
    assert cliente.get("/chamados/painel", headers=ana).json()["total"] == 1
    assert cliente.get("/chamados/painel", headers=carla).json()["total"] == 2


# ---------- regras de negócio (mantidas do monólito) ----------

def test_prazo_sla_segue_a_prioridade(cliente):
    for prioridade, horas in [("critica", 4), ("alta", 8), ("media", 24), ("baixa", 72)]:
        c = abrir(cliente, ana, prioridade=prioridade).json()
        assert datetime.fromisoformat(c["prazo_sla"]) - datetime.fromisoformat(c["criado_em"]) == timedelta(hours=horas)


def test_fluxo_completo_do_chamado(cliente, servicos_ok):
    cid = abrir(cliente, ana, ativo_id=1).json()["id"]
    r = cliente.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": CARLA})
    assert r.status_code == 200 and r.json()["status"] == "em_atendimento"
    r = cliente.patch(f"/chamados/{cid}/status", headers=carla, json={"status": "resolvido"})
    assert r.json()["status"] == "resolvido"
    r = cliente.patch(f"/chamados/{cid}/status", headers=ana, json={"status": "fechado"})
    assert r.json()["status"] == "fechado"
    assert cliente.post(f"/chamados/{cid}/comentarios", headers=ana, json={"texto": "tarde"}).status_code == 422


def test_transicao_invalida_de_status(cliente):
    cid = abrir(cliente, ana).json()["id"]
    r = cliente.patch(f"/chamados/{cid}/status", headers=carla, json={"status": "resolvido"})
    assert r.status_code == 422


def test_atribuir_a_quem_nao_e_tecnico(cliente, servicos_ok):
    cid = abrir(cliente, ana).json()["id"]
    assert cliente.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": ANA}).status_code == 422
    assert cliente.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": 999}).status_code == 404


def test_ativo_inexistente(cliente, servicos_ok):
    assert abrir(cliente, ana, ativo_id=999).status_code == 404


def test_eventos_sao_publicados_para_o_destinatario_certo(cliente, servicos_ok, eventos_publicados):
    cid = abrir(cliente, ana).json()["id"]
    cliente.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": CARLA})
    cliente.patch(f"/chamados/{cid}/status", headers=carla, json={"status": "resolvido"})
    assert [(tipo, dest) for tipo, dest, _ in eventos_publicados] == [
        ("ChamadoAberto", ANA), ("ChamadoAtribuido", CARLA), ("ChamadoResolvido", ANA),
    ]


def test_fila_fora_do_ar_nao_impede_o_fluxo(cliente, servicos_ok):
    cid = abrir(cliente, ana).json()["id"]  # a fila aponta para uma porta sem ninguém
    assert cliente.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": CARLA}).status_code == 200
    assert cliente.patch(f"/chamados/{cid}/status", headers=carla, json={"status": "resolvido"}).status_code == 200


def test_chamados_nao_guarda_mais_notificacoes(cliente):
    assert cliente.get("/notificacoes", headers=ana).status_code == 404


# ---------- comunicação entre serviços ----------

def test_token_do_usuario_e_repassado_aos_outros_servicos(cliente, servicos_ok):
    abrir(cliente, ana, ativo_id=1)
    assert servicos_ok == [ana["Authorization"].removeprefix("Bearer ")]


def test_inventario_fora_do_ar_da_503_com_equipamento(cliente):
    r = abrir(cliente, ana, ativo_id=1)  # sem simulação: tenta a rede de verdade
    assert r.status_code == 503 and "Inventário" in r.json()["detail"]


def test_inventario_fora_do_ar_nao_impede_chamado_sem_equipamento(cliente):
    assert abrir(cliente, ana).status_code == 201


def test_usuarios_fora_do_ar_da_503_ao_atribuir(cliente):
    cid = abrir(cliente, ana).json()["id"]
    r = cliente.patch(f"/chamados/{cid}/atribuir", headers=carla, json={"tecnico_id": CARLA})
    assert r.status_code == 503 and "Usuários" in r.json()["detail"]
    assert cliente.get(f"/chamados/{cid}", headers=carla).json()["status"] == "aberto"


# ---------- entrada e respostas ----------

def test_titulo_grande_demais(cliente):
    assert abrir(cliente, ana, titulo="x" * 500).status_code == 422


def test_requisicao_grande_demais(cliente):
    corpo = '{"titulo": "' + "x" * 70000 + '"}'
    r = cliente.post("/chamados", headers={**ana, "Content-Type": "application/json"}, content=corpo)
    assert r.status_code == 413


def test_texto_com_html_e_guardado_como_texto(cliente):
    r = abrir(cliente, ana, titulo="<script>alert(1)</script>")
    assert r.status_code == 201 and r.json()["titulo"] == "<script>alert(1)</script>"


def test_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
