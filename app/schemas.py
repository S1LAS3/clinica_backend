from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# --- Auth & User Schemas ---

class UserCreate(BaseModel):
    nome: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    matricula: Optional[str] = Field(default=None, max_length=50)
    telefone: str = Field(..., min_length=8, max_length=30)
    senha: str = Field(..., min_length=6, max_length=72)


class UserLogin(BaseModel):
    email: EmailStr
    senha: str = Field(..., min_length=1, max_length=72)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    email: EmailStr
    matricula: Optional[str] = None
    telefone: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- ClinicStatus Schemas ---

ClinicStatusValue = Literal["normal", "reduzido", "fechado"]


class ClinicStatusUpdate(BaseModel):
    status: ClinicStatusValue
    mensagem_destaque: str = Field(default="", max_length=500)


class ClinicStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: ClinicStatusValue
    mensagem_destaque: str
    atualizado_em: datetime


# --- Notice Schemas ---

class NoticeCreate(BaseModel):
    titulo: str = Field(..., min_length=3, max_length=200)
    conteudo: str = Field(..., min_length=3)
    urgente: bool = False
    fixado: bool = False


class NoticeUpdate(BaseModel):
    titulo: Optional[str] = Field(default=None, min_length=3, max_length=200)
    conteudo: Optional[str] = Field(default=None, min_length=3)
    urgente: Optional[bool] = None
    fixado: Optional[bool] = None


class NoticeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    titulo: str
    conteudo: str
    urgente: bool
    fixado: bool
    criado_em: datetime
    autor_id: int
    autor_nome: Optional[str] = None


# --- TimeSlot Schemas ---

class TimeSlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data: str
    horario_inicio: str
    horario_fim: str
    vagas_totais: int
    vagas_ocupadas: int
    bloqueado: bool
    motivo_bloqueio: Optional[str] = None


class SlotGenerateRequest(BaseModel):
    data_inicio: date
    data_fim: date
    dias_semana: list[int] = Field(
        default=[0, 1, 2, 3, 4],
        description="Dias da semana (0=Segunda, 6=Domingo)",
    )
    horario_inicio: str = Field(default="08:00", pattern=r"^\d{2}:\d{2}$")
    horario_fim: str = Field(default="12:00", pattern=r"^\d{2}:\d{2}$")
    duracao_minutos: int = Field(default=60, ge=15, le=240)
    vagas_por_horario: int = Field(default=3, ge=1, le=50)

    @field_validator("dias_semana")
    @classmethod
    def validate_weekdays(cls, value: list[int]) -> list[int]:
        if not value:
            raise ValueError("Informe ao menos um dia da semana.")
        for day in value:
            if day < 0 or day > 6:
                raise ValueError("Os dias da semana devem estar entre 0 (segunda) e 6 (domingo).")
        return sorted(set(value))


class SlotToggleBlockRequest(BaseModel):
    bloqueado: Optional[bool] = None
    motivo_bloqueio: Optional[str] = Field(default=None, max_length=255)


# --- Appointment Schemas ---

TipoAtendimentoValue = Literal["Avaliação inicial", "Dor/Urgência", "Limpeza", "Retorno"]
AppointmentStatusValue = Literal["agendado", "confirmado", "atendido", "faltou", "cancelado"]
AdminAppointmentStatusValue = Literal["confirmado", "atendido", "faltou", "cancelado"]


class AppointmentCreate(BaseModel):
    slot_id: int
    tipo_atendimento: TipoAtendimentoValue
    observacoes: Optional[str] = Field(default=None, max_length=500)


class AppointmentStatusUpdate(BaseModel):
    status: AdminAppointmentStatusValue


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    slot_id: int
    tipo_atendimento: str
    observacoes: Optional[str] = None
    status: str
    criado_em: datetime
    slot: Optional[TimeSlotOut] = None
    user: Optional[UserOut] = None
