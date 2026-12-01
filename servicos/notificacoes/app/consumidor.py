"""Consome os eventos da fila (Redis Stream) e grava as notificações.

Se o Redis cair, tenta de novo sozinho. Se este serviço cair, os eventos
ficam esperando na fila e são processados quando ele voltar.
"""
import logging
import threading
from datetime import datetime

import redis
from sqlalchemy.exc import IntegrityError

from app.config import CONSUMIDOR, GRUPO, REDIS_URL, STREAM
from app.database import SessionLocal
from app.modelos import Notificacao

log = logging.getLogger("notificacoes")


def _garantir_grupo(r: redis.Redis) -> None:
    try:
        r.xgroup_create(STREAM, GRUPO, id="0", mkstream=True)
    except redis.ResponseError as erro:
        if "BUSYGROUP" not in str(erro):  # o grupo já existe: tudo certo
            raise


def gravar(evento_id: str, campos: dict) -> None:
    with SessionLocal() as db:
        try:
            db.add(Notificacao(
                evento_id=evento_id, tipo=campos["tipo"], destinatario_id=int(campos["destinatario_id"]),
                mensagem=campos["mensagem"], criada_em=datetime.now(),
            ))
            db.commit()
        except IntegrityError:
            db.rollback()  # evento repetido: já foi gravado


def _processar(r: redis.Redis, resposta) -> None:
    for _, mensagens in resposta:
        for evento_id, campos in mensagens:
            try:
                gravar(evento_id, campos)
            except (KeyError, ValueError):
                log.warning("Evento %s inválido, descartado", evento_id)
            r.xack(STREAM, GRUPO, evento_id)


def consumir(parar: threading.Event) -> None:
    while not parar.is_set():
        try:
            r = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=2, socket_timeout=10)
            _garantir_grupo(r)
            while True:  # primeiro, o que ficou pendente de uma execução anterior
                resposta = r.xreadgroup(GRUPO, CONSUMIDOR, {STREAM: "0"}, count=50)
                if not resposta or not resposta[0][1]:
                    break
                _processar(r, resposta)
            while not parar.is_set():  # depois, os eventos novos
                resposta = r.xreadgroup(GRUPO, CONSUMIDOR, {STREAM: ">"}, count=50, block=5000)
                if resposta:
                    _processar(r, resposta)
        except redis.RedisError as erro:
            log.warning("Redis indisponível (%s); nova tentativa em 3 s", erro)
            parar.wait(3)
