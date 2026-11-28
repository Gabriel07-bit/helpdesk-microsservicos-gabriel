from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def cliente():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def servicos(monkeypatch):
    """Troca a rede por um simulador. `recebidas` guarda o que o gateway enviou aos serviços."""
    estado = SimpleNamespace(recebidas=[], responder=lambda req: httpx.Response(200, json={"ok": True}))

    def handler(request):
        estado.recebidas.append(request)
        return estado.responder(request)

    original = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda *a, **kw: original(*a, transport=httpx.MockTransport(handler), **kw))
    return estado
