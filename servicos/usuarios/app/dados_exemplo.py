"""Usuários de exemplo (só para aula). Só cria se o banco estiver vazio."""
import os

from sqlalchemy.orm import Session

from app.usuarios import repositorio, servico
from app.usuarios.esquemas import UsuarioCriar

USUARIOS = [
    ("Admin TI", "admin@empresa.com", "admin"),
    ("Ana Souza", "ana@empresa.com", "solicitante"),
    ("Bruno Lima", "bruno@empresa.com", "solicitante"),
    ("Carla Dias", "carla@empresa.com", "tecnico"),
    ("Diego Rocha", "diego@empresa.com", "tecnico"),
]


def carregar(db: Session) -> None:
    if repositorio.listar(db):
        return
    senha = os.getenv("SENHA_EXEMPLO", "Helpdesk2026")
    for nome, email, perfil in USUARIOS:
        servico.criar(db, UsuarioCriar(nome=nome, email=email, perfil=perfil, senha=senha))
