from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.database import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


class Candidate(Base):
    __tablename__ = "candidates"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    target_job: Mapped[str] = mapped_column(String(150))
    level: Mapped[str] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(2), default="fr")
    # Connexion (étape 8) : identifiant unique et mot de passe hashé (jamais en clair)
    username: Mapped[str | None] = mapped_column(String(50), unique=True, default=None)
    password_hash: Mapped[str | None] = mapped_column(String(200), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    cvs: Mapped[list["CV"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    interviews: Mapped[list["Interview"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    sessions: Mapped[list["AuthSession"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    games: Mapped[list["Game"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )


class Game(Base):
    """Partie d'Interview Escape Room (F3, étape 13) : 3 missions pour un poste visé."""

    __tablename__ = "games"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"))
    target_job: Mapped[str] = mapped_column(String(150))
    language: Mapped[str] = mapped_column(String(2), default="fr")
    # Copie de l'analyse du CV : les missions restent cohérentes même si le CV change
    cv_analysis: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    candidate: Mapped["Candidate"] = relationship(back_populates="games")
    missions: Mapped[list["Mission"]] = relationship(
        back_populates="game", cascade="all, delete-orphan", order_by="Mission.position"
    )


class Mission(Base):
    """Une mission : scénario écrit par le LLM (script) et progression du joueur (state)."""

    __tablename__ = "missions"

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[int] = mapped_column(ForeignKey("games.id"))
    position: Mapped[int] = mapped_column(Integer)  # 1, 2 ou 3
    kind: Mapped[str] = mapped_column(String(20))  # technique | relationnel | crise
    title: Mapped[str | None] = mapped_column(String(200), default=None)
    script: Mapped[str | None] = mapped_column(Text, default=None)  # généré au 1er lancement
    state: Mapped[str | None] = mapped_column(Text, default=None)
    status: Mapped[str] = mapped_column(String(20), default="a_jouer")  # a_jouer | en_cours | terminee
    best_score: Mapped[int | None] = mapped_column(Integer, default=None)  # sur 100
    plays: Mapped[int] = mapped_column(Integer, default=0)  # nombre de parties jouées
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    game: Mapped["Game"] = relationship(back_populates="missions")


class AuthSession(Base):
    """Session de connexion : empreinte du jeton remis au candidat."""

    __tablename__ = "sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

    candidate: Mapped["Candidate"] = relationship(back_populates="sessions")


class CV(Base):
    __tablename__ = "cvs"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"))
    file_path: Mapped[str] = mapped_column(String(300))
    extracted_text: Mapped[str | None] = mapped_column(Text, default=None)
    analysis: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    candidate: Mapped["Candidate"] = relationship(back_populates="cvs")


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[int] = mapped_column(primary_key=True)
    candidate_id: Mapped[int] = mapped_column(ForeignKey("candidates.id"))
    # Poste visé pour CET entretien (étape 12) : on peut s'entraîner pour plusieurs postes
    target_job: Mapped[str | None] = mapped_column(String(150), default=None)
    interview_type: Mapped[str] = mapped_column(String(30))
    difficulty: Mapped[str] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(2), default="fr")
    status: Mapped[str] = mapped_column(String(20), default="en_cours")
    # Progression de l'entretien en JSON (questions posées, relance, analyse du CV utilisée)
    state: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    candidate: Mapped["Candidate"] = relationship(back_populates="interviews")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="interview",
        cascade="all, delete-orphan",
        order_by="Message.position",
    )
    report: Mapped["Report | None"] = relationship(
        back_populates="interview", cascade="all, delete-orphan", uselist=False
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id"))
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer)

    interview: Mapped["Interview"] = relationship(back_populates="messages")


class Report(Base):
    __tablename__ = "reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey("interviews.id"))
    scores: Mapped[str | None] = mapped_column(Text, default=None)
    summary: Mapped[str | None] = mapped_column(Text, default=None)
    improvements: Mapped[str | None] = mapped_column(Text, default=None)
    # Rapport complet en JSON (justifications, points forts, reformulation...)
    details: Mapped[str | None] = mapped_column(Text, default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    interview: Mapped["Interview"] = relationship(back_populates="report")
