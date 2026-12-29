# Clínica Odontológica Universitária — Backend (MVP)

API REST em **FastAPI + SQLAlchemy + SQLite** para gestão, quadro de avisos e agendamento de consultas de uma clínica odontológica universitária gratuita.

## Estrutura do Projeto

```text
.
├── app/
│   ├── __init__.py
│   ├── auth.py        # Autenticação JWT e hash de senhas (bcrypt)
│   ├── database.py    # Conexão SQLite (clinica.db) e sessão SQLAlchemy
│   ├── main.py        # Aplicação FastAPI, CORS e rotas da API
│   ├── models.py      # Modelos ORM (User, ClinicStatus, Notice, TimeSlot, Appointment)
│   ├── schemas.py     # Schemas Pydantic de entrada e saída
│   └── seed.py        # Dados iniciais executados automaticamente se o banco estiver vazio
├── requirements.txt
└── README.md
```

## Requisitos

- Python 3.11+

## Como Instalar e Executar

1. Crie e ative um ambiente virtual:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

2. Instale as dependências:

```bash
pip install -r requirements.txt
```

3. Inicie o servidor com `uvicorn`:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Na primeira execução, o arquivo `clinica.db` será criado e populado automaticamente pelo `app/seed.py`.

4. Acesse a documentação interativa (Swagger UI):

- http://localhost:8000/docs

## Credenciais Iniciais (Seed)

- **Administrador:** `admin@clinica.edu` / `admin123`
- **Aluno:** `aluno@clinica.edu` / `aluno123`

## Principais Endpoints

### Públicos
- `GET /api/status` — Status atual da clínica (`normal`, `reduzido`, `fechado`).
- `GET /api/notices` — Lista avisos ordenados por fixado e mais recente.
- `GET /api/slots/available?data_inicio=YYYY-MM-DD&data_fim=YYYY-MM-DD` — Lista horários disponíveis e não bloqueados.

### Autenticação
- `POST /api/auth/register` — Cadastro de aluno.
- `POST /api/auth/login` — Login com retorno de token JWT.
- `GET /api/auth/me` — Dados do usuário autenticado.

### Área do Aluno (JWT)
- `POST /api/appointments` — Cria agendamento (máximo 1 ativo por aluno).
- `GET /api/appointments/me` — Lista agendamentos do aluno logado.
- `PATCH /api/appointments/{id}/cancel` — Cancela o próprio agendamento e libera a vaga.

### Área do Administrador (`role == 'admin'`)
- `PUT /api/admin/status` — Atualiza status e mensagem de destaque da clínica.
- `POST /api/admin/notices` | `PUT /api/admin/notices/{id}` | `DELETE /api/admin/notices/{id}` — CRUD de avisos.
- `POST /api/admin/slots/generate` — Gera horários em lote para uma faixa de datas.
- `PATCH /api/admin/slots/{id}/toggle-block` — Bloqueia ou desbloqueia um horário com motivo opcional.
- `GET /api/admin/appointments?data=YYYY-MM-DD` — Lista agendamentos do dia.
- `PATCH /api/admin/appointments/{id}/status` — Atualiza status (`confirmado`, `atendido`, `faltou`, `cancelado`).
