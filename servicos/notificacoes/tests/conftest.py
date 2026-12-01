import os

os.environ.setdefault("JWT_SEGREDO", "segredo-de-teste-com-mais-de-32-caracteres-ok")
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CONSUMIDOR_ATIVO"] = "0"  # nos testes, ninguém lê a fila de verdade

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import config, consumidor
from app.database import Base, get_db
from app.main import app


def token_com(usuario_id=1, chave=config.JWT_SEGREDO, algoritmo="HS256", expira_em=timedelta(hours=1)):
    agora = datetime.now(timezone.utc)
    dados = {"sub": str(usuario_id), "perfil": "solicitante", "iss": config.JWT_EMISSOR,
             "iat": agora - timedelta(hours=3), "exp": agora + expira_em}
    return jwt.encode(dados, chave, algorithm=algoritmo)


def cabecalho(usuario_id=1, **kw):
    return {"Authorization": f"Bearer {token_com(usuario_id, **kw)}"}


class FalsoRedis:
    """Só registra as confirmações (XACK) que o consumidor faz."""
    def __init__(self):
        self.confirmados = []

    def xack(self, stream, grupo, evento_id):
        self.confirmados.append(evento_id)


@pytest.fixture
def sessao(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Sessao = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

    def db_de_teste():
        db = Sessao()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = db_de_teste
    monkeypatch.setattr(consumidor, "SessionLocal", Sessao)
    yield Sessao
    app.dependency_overrides.clear()


@pytest.fixture
def cliente(sessao):
    with TestClient(app) as c:
        yield c
