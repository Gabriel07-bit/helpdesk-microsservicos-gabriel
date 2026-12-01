"""Publica eventos na fila (Redis Stream). Quem consome é o serviço de Notificações.

Se a fila estiver fora do ar, o erro é só registrado: abrir, atribuir e
resolver chamados continua funcionando.
"""
import logging

import redis

from app.config import REDIS_URL, STREAM

log = logging.getLogger("chamados")
_cliente: redis.Redis | None = None


def _redis() -> redis.Redis:
    global _cliente
    if _cliente is None:
        _cliente = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
    return _cliente


def publicar(tipo: str, destinatario_id: int, mensagem: str) -> None:
    try:
        _redis().xadd(
            STREAM, {"tipo": tipo, "destinatario_id": str(destinatario_id), "mensagem": mensagem},
            maxlen=10000, approximate=True,
        )
    except redis.RedisError as erro:
        log.warning("Fila indisponível; evento %s não publicado (%s)", tipo, erro)
