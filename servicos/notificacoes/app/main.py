"""Serviço de Notificações: consome eventos da fila e entrega os avisos de cada usuário."""
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import consumidor
from app.config import CONSUMIDOR_ATIVO, DOCS_ATIVA
from app.database import Base, engine
from app.rotas import router
from app.seguranca_http import CabecalhosDeSeguranca


@asynccontextmanager
async def ciclo_de_vida(app: FastAPI):
    Base.metadata.create_all(engine)
    parar = threading.Event()
    if CONSUMIDOR_ATIVO:
        threading.Thread(target=consumidor.consumir, args=(parar,), daemon=True).start()
    yield
    parar.set()


app = FastAPI(
    title="Serviço de Notificações", version="1.0.0", lifespan=ciclo_de_vida,
    docs_url="/docs" if DOCS_ATIVA else None, redoc_url=None,
    openapi_url="/openapi.json" if DOCS_ATIVA else None,
)
app.add_middleware(CabecalhosDeSeguranca)
app.include_router(router)


@app.get("/saude", tags=["Saúde"])
def saude():
    return {"status": "ok", "servico": "notificacoes"}
