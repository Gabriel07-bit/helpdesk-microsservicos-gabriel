import os

os.environ.setdefault("JWT_SEGREDO", "segredo-de-teste-com-mais-de-32-caracteres-ok")
os.environ["DADOS_EXEMPLO"] = "0"
os.environ["DATABASE_URL"] = "sqlite://"

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import config
from app.database import Base, get_db
from app.main import app


def cabecalho(perfil="tecnico", usuario_id=1):
    """Token válido, como se viesse do serviço de Usuários (mesmo segredo)."""
    agora = datetime.now(timezone.utc)
    token = jwt.encode({"sub": str(usuario_id), "perfil": perfil, "iss": config.JWT_EMISSOR,
                        "iat": agora, "exp": agora + timedelta(hours=1)}, config.JWT_SEGREDO, algorithm="HS256")
    return {"Authorization": f"Bearer {token}"}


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
