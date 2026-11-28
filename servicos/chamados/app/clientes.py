"""Chamadas HTTP aos serviços de Usuários e Inventário.

Sempre com timeout e repassando o token do usuário. Se o outro serviço
estiver fora do ar ou lento, levanta ServicoIndisponivel (vira erro 503).
"""
from dataclasses import dataclass

import httpx

from app.config import INVENTARIO_URL, TIMEOUT_SEGUNDOS, USUARIOS_URL
from app.erros import NaoEncontrado, RegraDeNegocio, ServicoIndisponivel


@dataclass
class Tecnico:
    id: int
    nome: str


def _get(base: str, caminho: str, token: str, nome_servico: str) -> httpx.Response:
    aviso = f"O serviço de {nome_servico} está indisponível no momento. Tente novamente em instantes."
    try:
        resposta = httpx.get(base + caminho, headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT_SEGUNDOS)
    except httpx.HTTPError:
        raise ServicoIndisponivel(aviso)
    if resposta.status_code not in (200, 404):
        raise ServicoIndisponivel(aviso)
    return resposta


def obter_ativo(ativo_id: int, token: str) -> dict:
    resposta = _get(INVENTARIO_URL, f"/ativos/{ativo_id}", token, "Inventário")
    if resposta.status_code == 404:
        raise NaoEncontrado(f"Ativo {ativo_id} não encontrado.")
    return resposta.json()


def obter_tecnico(usuario_id: int, token: str) -> Tecnico:
    resposta = _get(USUARIOS_URL, f"/usuarios/{usuario_id}", token, "Usuários")
    if resposta.status_code == 404:
        raise NaoEncontrado(f"Usuário {usuario_id} não encontrado.")
    dados = resposta.json()
    if dados.get("perfil") != "tecnico":
        raise RegraDeNegocio(f"Usuário {usuario_id} não é técnico.")
    return Tecnico(id=dados["id"], nome=dados["nome"])
