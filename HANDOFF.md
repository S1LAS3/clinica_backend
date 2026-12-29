# HANDOFF — Backend MVP (Clínica Odontológica Universitária)

Documento de contexto técnico para continuidade do desenvolvimento por outros agentes ou desenvolvedores.

## 1. Estado Atual

- **Backend MVP concluído e validado** em FastAPI + SQLAlchemy + SQLite (`clinica.db`).
- **Ambiente virtual (`.venv`)** já criado em `/home/silassoares/projects/IHeath/back/.venv` com Python 3.15.3 e todas as dependências de `requirements.txt` instaladas (além de `httpx` para testes).
- **Banco de dados:** `clinica.db` não está pré-gerado no diretório; ele é criado e populado automaticamente no startup da aplicação (`lifespan` em `app/main.py` -> `Base.metadata.create_all` + `seed_database()`).
- **Testes:** Todos os fluxos principais (público, auth, aluno e admin) foram validados via `TestClient` durante a criação. Não há pasta `tests/` versionada no repositório ainda.

### Comando para subir a API localmente
```bash
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Documentação interativa: `http://localhost:8000/docs`.

---

## 2. Estrutura de Arquivos

- [requirements.txt](file:///home/silassoares/projects/IHeath/back/requirements.txt) — Dependências (`fastapi`, `uvicorn[standard]`, `sqlalchemy`, `pydantic[email]`, `python-jose[cryptography]`, `passlib[bcrypt]`, `bcrypt>=4.0.1,<4.2.0`, `python-multipart`).
- [app/database.py](file:///home/silassoares/projects/IHeath/back/app/database.py) — Engine SQLite (`sqlite:///./clinica.db`), `SessionLocal`, `Base` e `get_db()`.
- [app/models.py](file:///home/silassoares/projects/IHeath/back/app/models.py) — Modelos ORM:
  - `User` (`id`, `nome`, `email`, `matricula`, `telefone`, `senha_hash`, `role`: `'admin'` | `'aluno'`)
  - `ClinicStatus` (`id`, `status`: `'normal'` | `'reduzido'` | `'fechado'`, `mensagem_destaque`, `atualizado_em`)
  - `Notice` (`id`, `titulo`, `conteudo`, `urgente`, `fixado`, `criado_em`, `autor_id`)
  - `TimeSlot` (`id`, `data` `YYYY-MM-DD`, `horario_inicio` `HH:MM`, `horario_fim` `HH:MM`, `vagas_totais`, `vagas_ocupadas`, `bloqueado`, `motivo_bloqueio`)
  - `Appointment` (`id`, `user_id`, `slot_id`, `tipo_atendimento`, `observacoes`, `status`, `criado_em`)
- [app/schemas.py](file:///home/silassoares/projects/IHeath/back/app/schemas.py) — Schemas Pydantic v2 (`from_attributes=True`) e validações de entrada/saída.
- [app/auth.py](file:///home/silassoares/projects/IHeath/back/app/auth.py) — Hash bcrypt via `passlib`, JWT HS256 (`python-jose`), `get_current_user` e `get_current_admin`.
- [app/seed.py](file:///home/silassoares/projects/IHeath/back/app/seed.py) — Seed idempotente (executa apenas se `db.query(User).count() == 0`).
- [app/main.py](file:///home/silassoares/projects/IHeath/back/app/main.py) — Instância `app`, `CORSMiddleware` e todas as rotas da API.
- [README.md](file:///home/silassoares/projects/IHeath/back/README.md) — Guia rápido de instalação e uso.

---

## 3. Decisões Técnicas e Pontos de Atenção

1. **Compatibilidade `passlib` + `bcrypt`:**
   - `bcrypt` está fixado em `>=4.0.1,<4.2.0` no `requirements.txt` porque versões mais recentes do `bcrypt` quebram a leitura de versão interna do `passlib 1.7.4` / `1.9.x`.
2. **Autenticação JWT (`app/auth.py`):**
   - Usa `HTTPBearer` (aceita `Authorization: Bearer <token>` diretamente no Swagger UI e em chamadas JSON).
   - `SECRET_KEY` e `ACCESS_TOKEN_EXPIRE_MINUTES` leem variáveis de ambiente com fallback para desenvolvimento local (padrão 24h).
   - `POST /api/auth/register` e `POST /api/auth/login` recebem JSON (`UserCreate` / `UserLogin`) e retornam `TokenResponse` (`access_token`, `token_type`, `user`).
3. **CORS (`app/main.py`):**
   - Liberado para `http://localhost:5173` e `http://127.0.0.1:5173` (Vite/React local). Se o frontend rodar em outra porta/origem, adicionar em `allow_origins`.
4. **Dados do Seed (`app/seed.py`):**
   - Admin: `admin@clinica.edu` / `admin123`
   - Aluno principal para testes: `aluno@clinica.edu` / `aluno123` (mantido sem agendamento ativo para poder testar criação de consulta imediatamente).
   - Aluno demo secundário: `maria@clinica.edu` / `aluno123` (possui 1 agendamento `confirmado` no primeiro horário disponível).
   - Gera horários de 60 min (08:00–12:00 e 14:00–17:00, 3 vagas cada) para os próximos 14 dias úteis a partir de `date.today()`, com o 5º dia útil bloqueado e alguns horários ocupados/lotados.
5. **Regras de Negócio Implementadas (`app/main.py`):**
   - Aluno só pode ter **1 agendamento ativo** (`status` em `['agendado', 'confirmado']`) por vez.
   - `POST /api/appointments` incrementa `TimeSlot.vagas_ocupadas` e bloqueia se `slot.bloqueado` ou `vagas_ocupadas >= vagas_totais`.
   - `PATCH /api/appointments/{id}/cancel` (aluno dono do agendamento) decrementa `vagas_ocupadas`.
   - `PATCH /api/admin/appointments/{id}/status` (admin) também decrementa `vagas_ocupadas` ao mudar de ativo para `cancelado` e valida vaga disponível caso reative de `cancelado` para `confirmado`.

---

## 4. Mapa de Endpoints

### Públicos
- `GET /api/status`
- `GET /api/notices` (ordenado por `fixado` desc, `criado_em` desc, `id` desc)
- `GET /api/slots/available?data_inicio=YYYY-MM-DD&data_fim=YYYY-MM-DD` (filtra `bloqueado == False` e `vagas_ocupadas < vagas_totais`; padrão `data_inicio = hoje`)

### Autenticação
- `POST /api/auth/register` (`201`)
- `POST /api/auth/login` (`200`)
- `GET /api/auth/me` (`200`)

### Aluno (requer Bearer JWT)
- `POST /api/appointments` (`201`) — `tipo_atendimento` aceita: `"Avaliação inicial"`, `"Dor/Urgência"`, `"Limpeza"`, `"Retorno"`.
- `GET /api/appointments/me` (`200`)
- `PATCH /api/appointments/{appointment_id}/cancel` (`200`)

### Admin (requer Bearer JWT com `role == 'admin'`)
- `PUT /api/admin/status`
- `POST /api/admin/notices` | `PUT /api/admin/notices/{notice_id}` | `DELETE /api/admin/notices/{notice_id}`
- `POST /api/admin/slots/generate` (evita duplicatas por `(data, horario_inicio, horario_fim)` e retorna `{"criados", "ignorados", "slots"}`)
- `PATCH /api/admin/slots/{slot_id}/toggle-block` (aceita body opcional `{"bloqueado": bool, "motivo_bloqueio": str}`)
- `GET /api/admin/appointments?data=YYYY-MM-DD`
- `PATCH /api/admin/appointments/{appointment_id}/status` (`"confirmado"`, `"atendido"`, `"faltou"`, `"cancelado"`)

---

## 5. Próximos Passos Sugeridos

- **Integração Frontend:** Conectar o frontend (ex.: `http://localhost:5173`) usando o contrato acima.
- **Testes Automatizados:** Criar diretório `tests/` com `pytest` para manter cobertura contínua das regras de negócio.
- **Produção / Evolução de Schema:** Configurar `SECRET_KEY` via variável de ambiente, restringir `allow_origins` e adicionar Alembic caso o banco evolua para PostgreSQL ou sofra alterações de schema.
