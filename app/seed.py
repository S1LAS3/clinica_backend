from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.auth import get_password_hash
from app.database import Base, SessionLocal, engine
from app.models import Appointment, ClinicStatus, Notice, TimeSlot, User


def _next_business_days(start: date, count: int) -> list[date]:
    days: list[date] = []
    current = start
    while len(days) < count:
        if current.weekday() < 5:  # 0=Segunda .. 4=Sexta
            days.append(current)
        current += timedelta(days=1)
    return days


def seed_database(db: Session | None = None) -> None:
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True

    try:
        if db.query(User).count() > 0:
            return

        # 1. Usuários iniciais
        admin = User(
            nome="Coordenação da Clínica",
            email="admin@clinica.edu",
            matricula=None,
            telefone="(11) 3000-0001",
            senha_hash=get_password_hash("admin123"),
            role="admin",
        )
        aluno = User(
            nome="Aluno Demonstração",
            email="aluno@clinica.edu",
            matricula="202600123",
            telefone="(11) 99999-1234",
            senha_hash=get_password_hash("aluno123"),
            role="aluno",
        )
        paciente_demo = User(
            nome="Maria Oliveira",
            email="maria@clinica.edu",
            matricula="202600456",
            telefone="(11) 98888-5678",
            senha_hash=get_password_hash("aluno123"),
            role="aluno",
        )
        db.add_all([admin, aluno, paciente_demo])
        db.flush()

        # 2. Status inicial da clínica
        clinic_status = ClinicStatus(
            status="normal",
            mensagem_destaque="Atendimento normal hoje. Chegue com 15 minutos de antecedência.",
        )
        db.add(clinic_status)

        # 3. Avisos de exemplo (1 urgente e fixado)
        notices = [
            Notice(
                titulo="Uso obrigatório de documento com foto e máscara",
                conteudo=(
                    "Todos os pacientes e alunos devem apresentar documento oficial com foto "
                    "na recepção e utilizar máscara nas áreas clínicas."
                ),
                urgente=True,
                fixado=True,
                autor_id=admin.id,
            ),
            Notice(
                titulo="Funcionamento da triagem odontológica",
                conteudo=(
                    "Os atendimentos de avaliação inicial e urgência ocorrem de segunda a sexta, "
                    "das 08h às 12h e das 14h às 17h."
                ),
                urgente=False,
                fixado=True,
                autor_id=admin.id,
            ),
            Notice(
                titulo="Campanha de prevenção e limpeza bucal",
                conteudo=(
                    "Vagas abertas para profilaxia e orientação de higiene bucal durante este mês. "
                    "Agende seu horário pelo sistema."
                ),
                urgente=False,
                fixado=False,
                autor_id=admin.id,
            ),
        ]
        db.add_all(notices)

        # 4. Grade de horários para os próximos 14 dias úteis (manhã e tarde)
        business_days = _next_business_days(date.today(), 14)
        blocked_day_index = 4  # 5º dia útil bloqueado para demonstração

        morning_blocks = [
            ("08:00", "09:00"),
            ("09:00", "10:00"),
            ("10:00", "11:00"),
            ("11:00", "12:00"),
        ]
        afternoon_blocks = [
            ("14:00", "15:00"),
            ("15:00", "16:00"),
            ("16:00", "17:00"),
        ]

        created_slots: list[TimeSlot] = []
        for idx, day in enumerate(business_days):
            is_blocked = idx == blocked_day_index
            motivo = "Manutenção preventiva e esterilização" if is_blocked else None
            for inicio, fim in morning_blocks + afternoon_blocks:
                slot = TimeSlot(
                    data=day.isoformat(),
                    horario_inicio=inicio,
                    horario_fim=fim,
                    vagas_totais=3,
                    vagas_ocupadas=0,
                    bloqueado=is_blocked,
                    motivo_bloqueio=motivo,
                )
                db.add(slot)
                created_slots.append(slot)

        db.flush()

        # Ocupar alguns horários iniciais para demonstração
        available_slots = [s for s in created_slots if not s.bloqueado]
        if len(available_slots) >= 3:
            # Horário 0: 1 vaga ocupada por paciente_demo
            available_slots[0].vagas_ocupadas = 1
            db.add(
                Appointment(
                    user_id=paciente_demo.id,
                    slot_id=available_slots[0].id,
                    tipo_atendimento="Avaliação inicial",
                    observacoes="Primeira consulta na clínica.",
                    status="confirmado",
                )
            )

            # Horário 1: lotado para demonstrar indisponibilidade
            available_slots[1].vagas_ocupadas = available_slots[1].vagas_totais

            # Horário 2: 2 vagas ocupadas (ainda com 1 livre)
            available_slots[2].vagas_ocupadas = 2

        db.commit()
    finally:
        if close_db:
            db.close()


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    seed_database()
    print("Banco de dados inicializado com sucesso.")
