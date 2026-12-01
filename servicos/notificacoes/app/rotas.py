from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencias import UsuarioToken, usuario_atual
from app.database import get_db
from app.modelos import Notificacao

router = APIRouter(prefix="/notificacoes", tags=["Notificações"])


class NotificacaoSaida(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tipo: str
    destinatario_id: int
    mensagem: str
    criada_em: datetime


@router.get("", response_model=list[NotificacaoSaida])
def minhas_notificacoes(usuario: UsuarioToken = Depends(usuario_atual), db: Session = Depends(get_db)):
    consulta = select(Notificacao).where(Notificacao.destinatario_id == usuario.id).order_by(Notificacao.id)
    return list(db.scalars(consulta))
