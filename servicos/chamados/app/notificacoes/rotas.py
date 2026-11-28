from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.auth.dependencias import UsuarioToken, usuario_atual
from app.database import get_db
from app.notificacoes import servico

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
    return servico.listar(db, usuario.id)
