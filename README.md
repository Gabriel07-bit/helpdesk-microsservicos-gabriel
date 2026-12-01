# HelpDesk TI · versão microsserviços

**Vídeo de demonstração:** LINK_DO_VIDEO_AQUI

**Curso:** Análise e Desenvolvimento de Sistemas
**Disciplina:** Arquitetura de Software
**Aluno:** Gabriel Henrique · **Matrícula:** 01777141

Sistema de chamados de TI em **Python + FastAPI**, que antes era um monólito e agora está dividido em
**4 microsserviços** (Usuários, Inventário, Chamados e Notificações) atrás de um **API Gateway**,
com uma **fila de eventos (Redis)** entre Chamados e Notificações.
Cada serviço tem o **seu próprio banco de dados**, e tudo sobe com um único comando.

## Arquitetura

```mermaid
flowchart LR
    Tela[Navegador] -->|porta 8000| GW[API Gateway]
    GW -->|/auth, /usuarios| U[Serviço de Usuários]
    GW -->|/ativos| I[Serviço de Inventário]
    GW -->|/chamados| C[Serviço de Chamados]
    GW -->|/notificacoes| N[Serviço de Notificações]
    C -->|HTTP + token| U
    C -->|HTTP + token| I
    U --- BU[(Banco de Usuários)]
    I --- BI[(Banco de Inventário)]
    C --- BC[(Banco de Chamados)]
    N --- BN[(Banco de Notificações)]
    C -. evento .-> F[[Fila Redis]]
    F -.-> N
```

Só o gateway é acessível de fora (porta 8000). Os serviços e os bancos ficam numa rede interna do Docker,
sem nenhuma porta publicada.

| Serviço | Responsabilidade | Banco |
|---|---|---|
| **gateway** | Única porta de entrada: serve a tela e encaminha cada rota ao serviço dono dela | nenhum |
| **usuarios** | Cadastro de usuários, login e emissão dos tokens JWT | `usuarios.db` |
| **inventario** | Cadastro e consulta de equipamentos | `inventario.db` |
| **chamados** | Chamados, SLA e comentários; publica eventos na fila | `chamados.db` |
| **notificacoes** | Consome os eventos da fila e entrega os avisos de cada usuário | `notificacoes.db` |
| **redis** | Fila de eventos (Redis Stream) | volume próprio |

## Decisões de arquitetura

**1. Um banco por serviço, sem chave estrangeira entre eles.**
No monólito, `chamados` tinha chaves estrangeiras para `usuarios` e `ativos`. Isso não existe mais:
o serviço de Chamados guarda só o **id** do solicitante, do técnico e do equipamento, e confere se eles
existem **perguntando por HTTP** ao serviço dono do dado. Assim cada serviço pode mudar o próprio banco
sem quebrar os outros.

**2. Autenticação com JWT compartilhado.**
O serviço de Usuários é o único que confere senha e emite o token. Os demais serviços **só validam a
assinatura** do token (com o mesmo `JWT_SEGREDO`, vindo do `.env`) e leem o id e o perfil de dentro dele.
Nenhum serviço de fora do Usuários precisa de tabela de usuários.
O segredo passou a ser **obrigatório**: antes, se faltasse, o monólito gerava um aleatório, o que em
microsserviços faria cada serviço assinar com um segredo diferente.

**3. Repasse do token entre serviços.**
Quando Chamados consulta Usuários ou Inventário, ele repassa o `Authorization` do usuário que fez o pedido.
As regras de permissão continuam valendo em toda a cadeia.

**4. Falha de um serviço não derruba os outros.**
Toda chamada entre serviços tem **timeout** (3 s). Se o Inventário cair, abrir um chamado **sem
equipamento** continua funcionando; abrir **com equipamento** responde `503` com uma mensagem clara.
O gateway também responde `503` se o serviço de destino estiver fora do ar.

**5. Gateway como única porta de entrada.**
Centraliza o acesso, esconde a topologia interna e permite trocar ou escalar um serviço sem mudar a tela.

**6. Contêineres endurecidos.**
Todos rodam com usuário sem privilégio, sistema de arquivos somente leitura, sem capacidades extras
(`cap_drop: ALL`) e `no-new-privileges`. Só o volume do banco é gravável.

**7. Notificações por evento, com fila (Redis).**
O serviço de Chamados não chama mais as Notificações: ele **publica** os eventos `ChamadoAberto`,
`ChamadoAtribuido` e `ChamadoResolvido` numa fila (Redis Stream) e segue em frente. O serviço de
Notificações **consome** a fila e grava os avisos no banco dele. Se Notificações cair, os chamados continuam
sendo abertos e os eventos esperam na fila até o serviço voltar. Se a fila cair, Chamados só registra o
problema no log. Cada evento tem um id, então um evento repetido não gera aviso duplicado.

**8. Saúde agregada no gateway.**
`GET /saude` no gateway pergunta a cada serviço se está no ar e mostra o resumo (`ok` ou `degradado`).

## Trade-offs e limitações (o que muda ao sair do monólito)

- **Consistência eventual:** sem chave estrangeira, um chamado pode apontar para um usuário ou equipamento
  que foi removido depois. A validação acontece só na hora de criar ou atribuir.
- **Token vale até expirar:** como os serviços confiam no token, um usuário desativado continua com acesso
  até o token vencer (60 min por padrão). No monólito isso era conferido no banco a cada pedido.
- **Limite de tentativas de login em memória:** funciona com uma instância do serviço de Usuários; com
  várias, precisaria de um armazenamento compartilhado (por exemplo, Redis).
- **Entrega eventual das notificações:** o aviso chega alguns instantes depois do evento, e não no mesmo
  pedido. Em troca, Chamados não depende de Notificações.

## Como rodar

Precisa de Docker e Docker Compose.

```bash
cp .env.example .env
sed -i '/^JWT_SEGREDO=/d' .env
echo "JWT_SEGREDO=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')" >> .env
docker compose up --build
```

Abra http://localhost:8000. Para parar e apagar os bancos: `docker compose down -v`.

### Contas de exemplo

Todas usam a senha **`Helpdesk2026`** (só para aula; em produção use `DADOS_EXEMPLO=0`).

| E-mail | Perfil |
|---|---|
| `admin@empresa.com` | Administrador |
| `carla@empresa.com` | Técnica |
| `diego@empresa.com` | Técnico |
| `ana@empresa.com` | Solicitante |
| `bruno@empresa.com` | Solicitante |

## Rotas (todas pelo gateway, porta 8000)

| Método | Rota | Serviço | Quem pode |
|---|---|---|---|
| POST | `/auth/login` | Usuários | Todos |
| GET | `/auth/eu` | Usuários | Logado |
| POST / GET | `/usuarios` | Usuários | Admin / logado |
| POST / GET | `/ativos` | Inventário | Técnico e admin / logado |
| POST / GET | `/chamados` | Chamados | Logado (solicitante vê só os seus) |
| GET | `/chamados/painel` | Chamados | Logado |
| PATCH | `/chamados/{id}/atribuir` | Chamados | Técnico e admin |
| PATCH | `/chamados/{id}/status` | Chamados | Técnico e admin (solicitante: fechar ou reabrir) |
| POST | `/chamados/{id}/comentarios` | Chamados | Envolvidos |
| GET | `/notificacoes` | Notificações | Logado (só as próprias) |
| GET | `/saude` | Gateway | Todos (mostra quais serviços estão no ar) |

## Estrutura

```
servicos/
├── gateway/      # porta 8000: tela + encaminhamento de rotas
├── usuarios/     # login, JWT e usuários (banco próprio)
├── inventario/   # equipamentos (banco próprio)
├── chamados/     # chamados (banco próprio, chama os outros por HTTP, publica eventos)
└── notificacoes/ # consome eventos do Redis e entrega os avisos (banco próprio)
docker-compose.yml
```
