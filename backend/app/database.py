from datetime import UTC, datetime

from sqlalchemy import event, text, update
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from .models import Base, ExperimentRecord


def utc_now() -> datetime:
    return datetime.now(UTC)


def iso_time(value: datetime) -> str:
    return value.replace(tzinfo=UTC).isoformat() if value.tzinfo is None else value.isoformat()


class Database:
    def __init__(self, url: str | URL) -> None:
        self.engine = create_async_engine(url, pool_pre_ping=True)
        self.session = async_sessionmaker(self.engine, expire_on_commit=False)
        if self.engine.dialect.name == "sqlite":
            @event.listens_for(self.engine.sync_engine, "connect")
            def enable_foreign_keys(connection, _record):
                cursor = connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

    async def initialize(self) -> None:
        async with self.engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)
        async with self.session.begin() as session:
            await session.execute(
                update(ExperimentRecord)
                .where(ExperimentRecord.phase.in_(("waiting", "discussion", "voting")))
                .values(phase="interrupted", deadline=None, ended_at=utc_now())
            )

    async def ping(self) -> None:
        async with self.session() as session:
            await session.execute(text("SELECT 1"))
