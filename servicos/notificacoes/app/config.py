"""Configurações do serviço de Notificações."""
import os

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./notificacoes.db")

JWT_SEGREDO = os.getenv("JWT_SEGREDO") or ""
if len(JWT_SEGREDO) < 32:
    raise RuntimeError("Defina JWT_SEGREDO com 32+ caracteres no .env (igual em todos os serviços).")

JWT_ALGORITMO = "HS256"
JWT_EMISSOR = "helpdesk-ti"

# Fila de eventos (Redis Stream)
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
STREAM = "eventos-chamados"
GRUPO = "notificacoes"
CONSUMIDOR = "notificacoes-1"
CONSUMIDOR_ATIVO = os.getenv("CONSUMIDOR_ATIVO", "1") == "1"

TAMANHO_MAXIMO_REQUISICAO = 64 * 1024
DOCS_ATIVA = os.getenv("DOCS", "1") == "1"
