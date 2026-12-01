import os

os.environ.setdefault("JWT_SEGREDO", "segredo-de-teste-com-mais-de-32-caracteres-ok")
os.environ["DADOS_EXEMPLO"] = "0"
os.environ["DATABASE_URL"] = "sqlite://"
# Porta sem ninguém: simula Usuários e Inventário fora do ar
os.environ["USUARIOS_URL"] = "http://127.0.0.1:9"
os.environ["INVENTARIO_URL"] = "http://127.0.0.1:9"
os.environ["TIMEOUT_SEGUNDOS"] = "1"
os.environ["REDIS_URL"] = "redis://127.0.0.1:9/0"  # fila fora do ar

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import clientes, config, eventos
from app.database import Base, get_db
from app.erros import NaoEncontrado, RegraDeNegocio
from app.main import app

ADMIN, ANA, BIA, CARLA = 1, 2, 3, 4


def token(perfil="solicitante", usuario_id=ANA):
    agora = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(usuario_id), "perfil": perfil, "iss": config.JWT_EMISSOR,
                       "iat": agora, "exp": agora + timedelta(hours=1)}, config.JWT_SEGREDO, algorithm="HS256")


def cabecalho(perfil="solicitante", usuario_id=ANA):
    return {"Authorization": f"Bearer {token(perfil, usuario_id)}"}


@pytest.fixture
def sessao():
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
    yield Sessao
    app.dependency_overrides.clear()


@pytest.fixture
def cliente(sessao):
    with TestClient(app) as c:
        yield c


@pytest.fixture
def servicos_ok(monkeypatch):
    """Simula Usuários e Inventário no ar. Devolve a lista de tokens que foram repassados."""
    repassados = []

    def ativo(ativo_id, tk):
        repassados.append(tk)
        if ativo_id == 999:
            raise NaoEncontrado("Ativo 999 não encontrado.")
        return {"id": ativo_id}

    def tecnico(usuario_id, tk):
        repassados.append(tk)
        if usuario_id == CARLA:
            return clientes.Tecnico(id=CARLA, nome="Carla")
        if usuario_id == 999:
            raise NaoEncontrado("Usuário 999 não encontrado.")
        raise RegraDeNegocio(f"Usuário {usuario_id} não é técnico.")

    monkeypatch.setattr(clientes, "obter_ativo", ativo)
    monkeypatch.setattr(clientes, "obter_tecnico", tecnico)
    return repassados


@pytest.fixture
def eventos_publicados(monkeypatch):
    """Troca a fila por uma lista. Cada item é (tipo, destinatario_id, mensagem)."""
    publicados = []
    monkeypatch.setattr(eventos, "publicar", lambda tipo, destinatario_id, mensagem: publicados.append((tipo, destinatario_id, mensagem)))
    return publicados
