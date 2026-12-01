"""API Gateway: única porta de entrada do sistema.

Serve a tela do HelpDesk e encaminha cada rota para o serviço dono dela,
repassando o token (Authorization). Se um serviço estiver fora do ar, responde 503.
"""
import asyncio
from pathlib import Path

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse

from app.config import CHAMADOS_URL, INVENTARIO_URL, NOTIFICACOES_URL, TIMEOUT_SEGUNDOS, USUARIOS_URL
from app.seguranca_http import CabecalhosDeSeguranca

WEB = Path(__file__).parent / "web"

# primeiro pedaço da rota -> (endereço do serviço, nome para a mensagem de erro)
ROTAS = {
    "auth": (USUARIOS_URL, "Usuários"),
    "usuarios": (USUARIOS_URL, "Usuários"),
    "ativos": (INVENTARIO_URL, "Inventário"),
    "chamados": (CHAMADOS_URL, "Chamados"),
    "notificacoes": (NOTIFICACOES_URL, "Notificações"),
}
CABECALHOS_DE_IDA = {"authorization", "content-type", "accept"}

app = FastAPI(title="API Gateway", docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(CabecalhosDeSeguranca)


SERVICOS = {"usuarios": USUARIOS_URL, "inventario": INVENTARIO_URL, "chamados": CHAMADOS_URL, "notificacoes": NOTIFICACOES_URL}


async def _verificar(cliente: httpx.AsyncClient, nome: str, base: str) -> tuple[str, str]:
    try:
        resposta = await cliente.get(f"{base}/saude")
        return nome, "ok" if resposta.status_code == 200 else "com_problema"
    except httpx.HTTPError:
        return nome, "fora_do_ar"


@app.get("/saude", include_in_schema=False)
async def saude():
    """Pergunta a cada serviço se está no ar e resume o resultado."""
    async with httpx.AsyncClient(timeout=2) as cliente:
        resultados = await asyncio.gather(*(_verificar(cliente, n, b) for n, b in SERVICOS.items()))
    servicos = dict(resultados)
    geral = "ok" if all(s == "ok" for s in servicos.values()) else "degradado"
    return {"status": geral, "servico": "gateway", "servicos": servicos}


@app.get("/", include_in_schema=False)
def tela_inicial():
    return FileResponse(WEB / "index.html")


@app.get("/app.js", include_in_schema=False)
def script():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


@app.get("/estilo.css", include_in_schema=False)
def estilo():
    return FileResponse(WEB / "estilo.css", media_type="text/css")


@app.api_route("/{caminho:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
async def encaminhar(caminho: str, request: Request):
    destino = ROTAS.get(caminho.split("/", 1)[0])
    if destino is None:
        return JSONResponse(status_code=404, content={"detail": "Rota não encontrada."})
    base, nome = destino

    cabecalhos = {k: v for k, v in request.headers.items() if k.lower() in CABECALHOS_DE_IDA}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT_SEGUNDOS) as cliente:
            resposta = await cliente.request(
                request.method, f"{base}/{caminho}", params=request.query_params,
                content=await request.body(), headers=cabecalhos,
            )
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"detail": f"O serviço de {nome} está indisponível no momento."})

    volta = {}
    if "www-authenticate" in resposta.headers:
        volta["WWW-Authenticate"] = resposta.headers["www-authenticate"]
    return Response(
        content=resposta.content, status_code=resposta.status_code,
        media_type=resposta.headers.get("content-type"), headers=volta,
    )
