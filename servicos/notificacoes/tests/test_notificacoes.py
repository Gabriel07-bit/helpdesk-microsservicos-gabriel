"""Testes do serviço de Notificações: token, privacidade e consumo de eventos."""
from datetime import timedelta

from app import consumidor
from tests.conftest import FalsoRedis, cabecalho

EVENTO = {"tipo": "ChamadoAberto", "destinatario_id": "2", "mensagem": "para Ana"}


def test_rota_exige_login(cliente):
    assert cliente.get("/notificacoes").status_code == 401


def test_token_adulterado(cliente):
    h = {"Authorization": cabecalho()["Authorization"] + "x"}
    assert cliente.get("/notificacoes", headers=h).status_code == 401


def test_token_assinado_com_outro_segredo(cliente):
    h = cabecalho(chave="segredo-de-outra-pessoa-com-mais-de-32-caracteres")
    assert cliente.get("/notificacoes", headers=h).status_code == 401


def test_token_sem_assinatura_alg_none(cliente):
    assert cliente.get("/notificacoes", headers=cabecalho(chave=None, algoritmo="none")).status_code == 401


def test_token_expirado(cliente):
    assert cliente.get("/notificacoes", headers=cabecalho(expira_em=timedelta(hours=-2))).status_code == 401


def test_cada_um_ve_so_as_proprias_notificacoes(cliente):
    consumidor.gravar("1-0", EVENTO)
    consumidor.gravar("2-0", {**EVENTO, "destinatario_id": "4", "mensagem": "para Carla"})
    assert [n["mensagem"] for n in cliente.get("/notificacoes", headers=cabecalho(2)).json()] == ["para Ana"]
    assert [n["mensagem"] for n in cliente.get("/notificacoes", headers=cabecalho(4)).json()] == ["para Carla"]
    assert cliente.get("/notificacoes", headers=cabecalho(3)).json() == []


def test_evento_repetido_nao_duplica_o_aviso(cliente):
    consumidor.gravar("1-0", EVENTO)
    consumidor.gravar("1-0", EVENTO)
    assert len(cliente.get("/notificacoes", headers=cabecalho(2)).json()) == 1


def test_evento_valido_e_gravado_e_invalido_e_descartado(cliente):
    r = FalsoRedis()
    consumidor._processar(r, [("eventos-chamados", [("1-0", EVENTO), ("2-0", {"tipo": "quebrado"})])])
    assert r.confirmados == ["1-0", "2-0"]  # os dois saem da fila: o ruim não trava os próximos
    assert len(cliente.get("/notificacoes", headers=cabecalho(2)).json()) == 1


def test_saude_e_cabecalhos_de_seguranca(cliente):
    r = cliente.get("/saude")
    assert r.json()["servico"] == "notificacoes"
    assert r.headers["x-content-type-options"] == "nosniff"
