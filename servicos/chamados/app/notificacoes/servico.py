"""Notificações (por enquanto dentro do serviço de Chamados; no bônus viram um serviço à parte)."""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.notificacoes.modelos import Notificacao


def notificar(db: Session, tipo: str, destinatario_id: int, mensagem: str) -> Notificacao:
    aviso = Notificacao(tipo=tipo, destinatario_id=destinatario_id, mensagem=mensagem, criada_em=datetime.now())
    db.add(aviso)
    db.commit()
    db.refresh(aviso)
    return aviso


def listar(db: Session, destinatario_id: int) -> list[Notificacao]:
    consulta = select(Notificacao).where(Notificacao.destinatario_id == destinatario_id).order_by(Notificacao.id)
    return list(db.scalars(consulta))
