"""Configurações do serviço de Chamados."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./chamados.db")

JWT_SEGREDO = os.getenv("JWT_SEGREDO") or ""
if len(JWT_SEGREDO) < 32:
    raise RuntimeError("Defina JWT_SEGREDO com 32+ caracteres no .env (igual em todos os serviços).")

JWT_ALGORITMO = "HS256"
JWT_EMISSOR = "helpdesk-ti"

# Endereços dos outros serviços (dentro do Docker, pelo nome do serviço)
USUARIOS_URL = os.getenv("USUARIOS_URL", "http://usuarios:8000")
INVENTARIO_URL = os.getenv("INVENTARIO_URL", "http://inventario:8000")
TIMEOUT_SEGUNDOS = float(os.getenv("TIMEOUT_SEGUNDOS", "3"))

REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
STREAM = "eventos-chamados"

TAMANHO_MAXIMO_REQUISICAO = 64 * 1024
DOCS_ATIVA = os.getenv("DOCS", "1") == "1"
