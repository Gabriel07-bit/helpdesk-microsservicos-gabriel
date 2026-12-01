from datetime import datetime

from sqlalchemy import DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Notificacao(Base):
    __tablename__ = "notificacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    # id do evento na fila: garante que um evento repetido não gera aviso duplicado
    evento_id: Mapped[str] = mapped_column(String(40), unique=True)
    tipo: Mapped[str] = mapped_column(String(40))
    destinatario_id: Mapped[int] = mapped_column()
    mensagem: Mapped[str] = mapped_column(String(500))
    criada_em: Mapped[datetime] = mapped_column(DateTime)
