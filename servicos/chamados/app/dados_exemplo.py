"""Chamados de exemplo (só para aula). Usa os ids dos usuários e ativos de exemplo."""
from datetime import datetime

from sqlalchemy.orm import Session

from app.chamados import repositorio, servico
from app.chamados.modelos import Chamado
from app.notificacoes import servico as notificacoes

ANA, BRUNO, CARLA = 2, 3, 4   # ids criados pelo serviço de Usuários


def carregar(db: Session) -> None:
    if repositorio.listar(db):
        return

    def novo(titulo, descricao, prioridade, solicitante_id, ativo_id=None):
        agora = datetime.now()
        c = repositorio.salvar(db, Chamado(
            titulo=titulo, descricao=descricao, prioridade=prioridade, status="aberto",
            solicitante_id=solicitante_id, ativo_id=ativo_id, criado_em=agora,
            prazo_sla=servico.calcular_prazo(prioridade, agora),
        ))
        notificacoes.notificar(db, "ChamadoAberto", solicitante_id,
                               f"Seu chamado #{c.id} foi aberto. Prazo: {c.prazo_sla:%d/%m %H:%M}.")
        return c

    c1 = novo("Computador não liga", "Apertei o botão e nada acontece.", "alta", ANA, 1)
    novo("Impressora atolando papel", "Atola a cada 3 folhas.", "media", BRUNO, 2)
    novo("Acesso ao sistema de RH", "Preciso de acesso para a nova estagiária.", "baixa", BRUNO)
    c1.tecnico_id = CARLA
    c1.status = "em_atendimento"
    repositorio.salvar(db, c1)
    notificacoes.notificar(db, "ChamadoAtribuido", CARLA, f"O chamado #{c1.id} foi atribuído a você.")
