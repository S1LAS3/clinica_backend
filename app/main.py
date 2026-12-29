from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import desc
from sqlalchemy.orm import Session, joinedload

from app.auth import (
    create_access_token,
    get_current_admin,
    get_current_user,
    get_password_hash,
    verify_password,
)
from app.database import Base, engine, get_db
from app.models import Appointment, ClinicStatus, Notice, TimeSlot, User
from app.schemas import (
    AppointmentCreate,
    AppointmentOut,
    AppointmentStatusUpdate,
    ClinicStatusOut,
    ClinicStatusUpdate,
    NoticeCreate,
    NoticeOut,
    NoticeUpdate,
    SlotGenerateRequest,
    SlotToggleBlockRequest,
    TimeSlotOut,
    TokenResponse,
    UserCreate,
    UserLogin,
    UserOut,
)
from app.seed import seed_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    seed_database()
    yield


app = FastAPI(
    title="Clínica Odontológica Universitária - API",
    description="MVP para gestão, quadro de avisos e agendamento de consultas.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "https://clinica-frontend-1dgq67k0r-silas-de-sousas-projects.vercel.app"
    ],
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _notice_to_out(notice: Notice) -> NoticeOut:
    return NoticeOut(
        id=notice.id,
        titulo=notice.titulo,
        conteudo=notice.conteudo,
        urgente=notice.urgente,
        fixado=notice.fixado,
        criado_em=notice.criado_em,
        autor_id=notice.autor_id,
        autor_nome=notice.autor.nome if notice.autor else None,
    )


def _parse_hhmm(value: str) -> datetime:
    try:
        return datetime.strptime(value, "%H:%M")
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Horário inválido '{value}'. Use o formato HH:MM.",
        )


# =============================================================================
# ENDPOINTS PÚBLICOS
# =============================================================================


@app.get("/api/status", response_model=ClinicStatusOut, tags=["Público"])
def get_clinic_status(db: Session = Depends(get_db)):
    clinic_status = db.query(ClinicStatus).order_by(ClinicStatus.id.desc()).first()
    if clinic_status is None:
        clinic_status = ClinicStatus(
            status="normal",
            mensagem_destaque="Atendimento normal.",
        )
        db.add(clinic_status)
        db.commit()
        db.refresh(clinic_status)
    return clinic_status


@app.get("/api/notices", response_model=list[NoticeOut], tags=["Público"])
def list_notices(db: Session = Depends(get_db)):
    notices = (
        db.query(Notice)
        .options(joinedload(Notice.autor))
        .order_by(desc(Notice.fixado), desc(Notice.criado_em), desc(Notice.id))
        .all()
    )
    return [_notice_to_out(n) for n in notices]


@app.get("/api/slots/available", response_model=list[TimeSlotOut], tags=["Público"])
def list_available_slots(
    data_inicio: Optional[date] = Query(default=None, description="Data inicial (YYYY-MM-DD)"),
    data_fim: Optional[date] = Query(default=None, description="Data final (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    start_date = data_inicio or date.today()
    query = db.query(TimeSlot).filter(
        TimeSlot.bloqueado.is_(False),
        TimeSlot.vagas_ocupadas < TimeSlot.vagas_totais,
        TimeSlot.data >= start_date.isoformat(),
    )
    if data_fim is not None:
        if data_fim < start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="data_fim não pode ser anterior a data_inicio.",
            )
        query = query.filter(TimeSlot.data <= data_fim.isoformat())

    return query.order_by(TimeSlot.data.asc(), TimeSlot.horario_inicio.asc()).all()


# =============================================================================
# AUTENTICAÇÃO
# =============================================================================


@app.post(
    "/api/auth/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Autenticação"],
)
def register_student(payload: UserCreate, db: Session = Depends(get_db)):
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Já existe um usuário cadastrado com este e-mail.",
        )

    user = User(
        nome=payload.nome.strip(),
        email=payload.email.lower(),
        matricula=payload.matricula.strip() if payload.matricula else None,
        telefone=payload.telefone.strip(),
        senha_hash=get_password_hash(payload.senha),
        role="aluno",
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@app.post("/api/auth/login", response_model=TokenResponse, tags=["Autenticação"])
def login(payload: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.senha, user.senha_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou senha inválidos.",
        )

    token = create_access_token({"sub": str(user.id), "role": user.role})
    return TokenResponse(access_token=token, user=UserOut.model_validate(user))


@app.get("/api/auth/me", response_model=UserOut, tags=["Autenticação"])
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


# =============================================================================
# ÁREA DO ALUNO (AUTENTICADO)
# =============================================================================


@app.post(
    "/api/appointments",
    response_model=AppointmentOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Aluno"],
)
def create_appointment(
    payload: AppointmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    active_appointment = (
        db.query(Appointment)
        .filter(
            Appointment.user_id == current_user.id,
            Appointment.status.in_(["agendado", "confirmado"]),
        )
        .first()
    )
    if active_appointment is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Você já possui um agendamento ativo. Cancele-o antes de agendar outro.",
        )

    slot = db.query(TimeSlot).filter(TimeSlot.id == payload.slot_id).first()
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Horário não encontrado.",
        )
    if slot.bloqueado:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Este horário está bloqueado para agendamentos.",
        )
    if slot.vagas_ocupadas >= slot.vagas_totais:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Não há vagas disponíveis neste horário.",
        )

    appointment = Appointment(
        user_id=current_user.id,
        slot_id=slot.id,
        tipo_atendimento=payload.tipo_atendimento,
        observacoes=payload.observacoes.strip() if payload.observacoes else None,
        status="agendado",
    )
    slot.vagas_ocupadas += 1

    db.add(appointment)
    db.commit()
    db.refresh(appointment)

    return (
        db.query(Appointment)
        .options(joinedload(Appointment.slot), joinedload(Appointment.user))
        .filter(Appointment.id == appointment.id)
        .first()
    )


@app.get("/api/appointments/me", response_model=list[AppointmentOut], tags=["Aluno"])
def list_my_appointments(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Appointment)
        .options(joinedload(Appointment.slot))
        .filter(Appointment.user_id == current_user.id)
        .order_by(desc(Appointment.criado_em), desc(Appointment.id))
        .all()
    )


@app.patch("/api/appointments/{appointment_id}/cancel", response_model=AppointmentOut, tags=["Aluno"])
def cancel_my_appointment(
    appointment_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    appointment = (
        db.query(Appointment)
        .options(joinedload(Appointment.slot))
        .filter(Appointment.id == appointment_id)
        .first()
    )
    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agendamento não encontrado.",
        )
    if appointment.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Você não tem permissão para cancelar este agendamento.",
        )
    if appointment.status not in ("agendado", "confirmado"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Não é possível cancelar um agendamento com status '{appointment.status}'.",
        )

    appointment.status = "cancelado"
    if appointment.slot and appointment.slot.vagas_ocupadas > 0:
        appointment.slot.vagas_ocupadas -= 1

    db.commit()
    db.refresh(appointment)
    return appointment


# =============================================================================
# ÁREA DO ADMINISTRADOR (role == 'admin')
# =============================================================================


@app.put("/api/admin/status", response_model=ClinicStatusOut, tags=["Admin"])
def update_clinic_status(
    payload: ClinicStatusUpdate,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    clinic_status = db.query(ClinicStatus).order_by(ClinicStatus.id.desc()).first()
    if clinic_status is None:
        clinic_status = ClinicStatus(
            status=payload.status,
            mensagem_destaque=payload.mensagem_destaque.strip(),
        )
        db.add(clinic_status)
    else:
        clinic_status.status = payload.status
        clinic_status.mensagem_destaque = payload.mensagem_destaque.strip()

    db.commit()
    db.refresh(clinic_status)
    return clinic_status


@app.post(
    "/api/admin/notices",
    response_model=NoticeOut,
    status_code=status.HTTP_201_CREATED,
    tags=["Admin"],
)
def create_notice(
    payload: NoticeCreate,
    admin_user: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    notice = Notice(
        titulo=payload.titulo.strip(),
        conteudo=payload.conteudo.strip(),
        urgente=payload.urgente,
        fixado=payload.fixado,
        autor_id=admin_user.id,
    )
    db.add(notice)
    db.commit()
    db.refresh(notice)
    return _notice_to_out(notice)


@app.put("/api/admin/notices/{notice_id}", response_model=NoticeOut, tags=["Admin"])
def update_notice(
    notice_id: int,
    payload: NoticeUpdate,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    notice = (
        db.query(Notice)
        .options(joinedload(Notice.autor))
        .filter(Notice.id == notice_id)
        .first()
    )
    if notice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aviso não encontrado.",
        )

    if payload.titulo is not None:
        notice.titulo = payload.titulo.strip()
    if payload.conteudo is not None:
        notice.conteudo = payload.conteudo.strip()
    if payload.urgente is not None:
        notice.urgente = payload.urgente
    if payload.fixado is not None:
        notice.fixado = payload.fixado

    db.commit()
    db.refresh(notice)
    return _notice_to_out(notice)


@app.delete(
    "/api/admin/notices/{notice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Admin"],
)
def delete_notice(
    notice_id: int,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    notice = db.query(Notice).filter(Notice.id == notice_id).first()
    if notice is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Aviso não encontrado.",
        )
    db.delete(notice)
    db.commit()


@app.post("/api/admin/slots/generate", tags=["Admin"])
def generate_slots(
    payload: SlotGenerateRequest,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    if payload.data_fim < payload.data_inicio:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="data_fim não pode ser anterior a data_inicio.",
        )

    start_time = _parse_hhmm(payload.horario_inicio)
    end_time = _parse_hhmm(payload.horario_fim)
    if end_time <= start_time:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="horario_fim deve ser posterior a horario_inicio.",
        )

    step = timedelta(minutes=payload.duracao_minutos)
    created: list[TimeSlot] = []
    skipped = 0

    current_date = payload.data_inicio
    while current_date <= payload.data_fim:
        if current_date.weekday() in payload.dias_semana:
            date_str = current_date.isoformat()
            slot_start = start_time
            while slot_start + step <= end_time:
                slot_end = slot_start + step
                inicio_str = slot_start.strftime("%H:%M")
                fim_str = slot_end.strftime("%H:%M")

                exists = (
                    db.query(TimeSlot)
                    .filter(
                        TimeSlot.data == date_str,
                        TimeSlot.horario_inicio == inicio_str,
                        TimeSlot.horario_fim == fim_str,
                    )
                    .first()
                )
                if exists:
                    skipped += 1
                else:
                    slot = TimeSlot(
                        data=date_str,
                        horario_inicio=inicio_str,
                        horario_fim=fim_str,
                        vagas_totais=payload.vagas_por_horario,
                        vagas_ocupadas=0,
                        bloqueado=False,
                    )
                    db.add(slot)
                    created.append(slot)

                slot_start = slot_end
        current_date += timedelta(days=1)

    db.commit()
    for slot in created:
        db.refresh(slot)

    return {
        "criados": len(created),
        "ignorados": skipped,
        "slots": [TimeSlotOut.model_validate(s) for s in created],
    }


@app.patch("/api/admin/slots/{slot_id}/toggle-block", response_model=TimeSlotOut, tags=["Admin"])
def toggle_block_slot(
    slot_id: int,
    payload: Optional[SlotToggleBlockRequest] = None,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    slot = db.query(TimeSlot).filter(TimeSlot.id == slot_id).first()
    if slot is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Horário não encontrado.",
        )

    if payload is not None and payload.bloqueado is not None:
        slot.bloqueado = payload.bloqueado
    else:
        slot.bloqueado = not slot.bloqueado

    if slot.bloqueado:
        if payload is not None and payload.motivo_bloqueio is not None:
            slot.motivo_bloqueio = payload.motivo_bloqueio.strip() or None
    else:
        slot.motivo_bloqueio = None

    db.commit()
    db.refresh(slot)
    return slot


@app.get("/api/admin/appointments", response_model=list[AppointmentOut], tags=["Admin"])
def list_admin_appointments(
    data: Optional[date] = Query(default=None, description="Filtrar por data (YYYY-MM-DD)"),
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Appointment)
        .join(TimeSlot, Appointment.slot_id == TimeSlot.id)
        .options(joinedload(Appointment.slot), joinedload(Appointment.user))
    )
    if data is not None:
        query = query.filter(TimeSlot.data == data.isoformat())

    return query.order_by(TimeSlot.data.asc(), TimeSlot.horario_inicio.asc(), Appointment.id.asc()).all()


@app.patch(
    "/api/admin/appointments/{appointment_id}/status",
    response_model=AppointmentOut,
    tags=["Admin"],
)
def update_appointment_status(
    appointment_id: int,
    payload: AppointmentStatusUpdate,
    _: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    appointment = (
        db.query(Appointment)
        .options(joinedload(Appointment.slot), joinedload(Appointment.user))
        .filter(Appointment.id == appointment_id)
        .first()
    )
    if appointment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Agendamento não encontrado.",
        )

    previous_status = appointment.status
    new_status = payload.status

    if previous_status in ("agendado", "confirmado") and new_status == "cancelado":
        if appointment.slot and appointment.slot.vagas_ocupadas > 0:
            appointment.slot.vagas_ocupadas -= 1
    elif previous_status == "cancelado" and new_status == "confirmado":
        if appointment.slot:
            if appointment.slot.bloqueado or appointment.slot.vagas_ocupadas >= appointment.slot.vagas_totais:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Não há vagas disponíveis para reativar este agendamento.",
                )
            appointment.slot.vagas_ocupadas += 1

    appointment.status = new_status
    db.commit()
    db.refresh(appointment)
    return appointment
