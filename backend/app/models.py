from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    JSON, CheckConstraint, DateTime, ForeignKey, ForeignKeyConstraint, Index, String,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def new_id() -> str:
    return str(uuid4())


class Base(DeclarativeBase):
    pass


class ExperimentRecord(Base):
    __tablename__ = "experiment_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    config: Mapped[dict] = mapped_column(JSON)
    phase: Mapped[str] = mapped_column(String(16))
    round_number: Mapped[int]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deadline: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    winner: Mapped[str | None] = mapped_column(String(1))
    outcome: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))


class Participant(Base):
    __tablename__ = "participants"
    __table_args__ = (
        UniqueConstraint("session_id", "label"),
        CheckConstraint("label in ('A', 'B', 'C')"),
        CheckConstraint("kind in ('human', 'ai')"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(ForeignKey("experiment_sessions.id"))
    label: Mapped[str] = mapped_column(String(1))
    kind: Mapped[str] = mapped_column(String(5))
    credential_hash: Mapped[str | None] = mapped_column(String(64), unique=True)
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "sender"], ["participants.session_id", "participants.label"],
        ),
        CheckConstraint("round_number in (1, 2)"),
        Index("ix_messages_session_time", "session_id", "sent_at", "id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(36))
    sender: Mapped[str] = mapped_column(String(1))
    round_number: Mapped[int]
    text: Mapped[str] = mapped_column(String(500))
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Vote(Base):
    __tablename__ = "votes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["session_id", "voter"], ["participants.session_id", "participants.label"],
        ),
        ForeignKeyConstraint(
            ["session_id", "selected"], ["participants.session_id", "participants.label"],
        ),
        UniqueConstraint("session_id", "round_number", "voter"),
        CheckConstraint("round_number in (1, 2)"),
        CheckConstraint(
            "(selected is null and submitted_at is null) or "
            "(selected is not null and submitted_at is not null)"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    session_id: Mapped[str] = mapped_column(String(36))
    voter: Mapped[str] = mapped_column(String(1))
    round_number: Mapped[int]
    selected: Mapped[str | None] = mapped_column(String(1))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
