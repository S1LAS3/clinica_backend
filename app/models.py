from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    matricula = Column(String(50), nullable=True)
    telefone = Column(String(30), nullable=False)
    senha_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="aluno")  # 'admin' ou 'aluno'

    notices = relationship("Notice", back_populates="autor")
    appointments = relationship("Appointment", back_populates="user")


class ClinicStatus(Base):
    __tablename__ = "clinic_status"

    id = Column(Integer, primary_key=True, index=True)
    status = Column(String(20), nullable=False, default="normal")  # 'normal', 'reduzido', 'fechado'
    mensagem_destaque = Column(String(500), nullable=False, default="")
    atualizado_em = Column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)


class Notice(Base):
    __tablename__ = "notices"

    id = Column(Integer, primary_key=True, index=True)
    titulo = Column(String(200), nullable=False)
    conteudo = Column(Text, nullable=False)
    urgente = Column(Boolean, nullable=False, default=False)
    fixado = Column(Boolean, nullable=False, default=False)
    criado_em = Column(DateTime(timezone=True), nullable=False, default=utcnow)
    autor_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    autor = relationship("User", back_populates="notices")


class TimeSlot(Base):
    __tablename__ = "time_slots"

    id = Column(Integer, primary_key=True, index=True)
    data = Column(String(10), index=True, nullable=False)  # YYYY-MM-DD
    horario_inicio = Column(String(5), nullable=False)  # HH:MM
    horario_fim = Column(String(5), nullable=False)  # HH:MM
    vagas_totais = Column(Integer, nullable=False, default=1)
    vagas_ocupadas = Column(Integer, nullable=False, default=0)
    bloqueado = Column(Boolean, nullable=False, default=False)
    motivo_bloqueio = Column(String(255), nullable=True)

    appointments = relationship("Appointment", back_populates="slot")


class Appointment(Base):
    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    slot_id = Column(Integer, ForeignKey("time_slots.id"), nullable=False, index=True)
    tipo_atendimento = Column(String(50), nullable=False)
    observacoes = Column(Text, nullable=True)
    status = Column(String(20), nullable=False, default="agendado")
    criado_em = Column(DateTime(timezone=True), nullable=False, default=utcnow)

    user = relationship("User", back_populates="appointments")
    slot = relationship("TimeSlot", back_populates="appointments")
