import asyncio
import hashlib
import logging
import random
import secrets
from dataclasses import dataclass, field
from datetime import UTC, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .agents import Agent, AgentContext, SimulatedAgent, perspective_for
from .config import Config
from .database import Database, iso_time, utc_now
from .election import elect
from .models import ExperimentRecord, Message, Participant, Vote
from .schemas import (
    LABELS, Label, PublicMessage, Result, SendMessage, Snapshot, SubmitVote, chat_text,
)

logger = logging.getLogger(__name__)
Event = dict | int


class ActionError(Exception):
    pass


@dataclass(eq=False)
class Peer:
    label: Label
    outbox: asyncio.Queue[Event] = field(default_factory=lambda: asyncio.Queue(maxsize=32))
    closing: bool = False

    def send(self, event: dict) -> None:
        if self.closing:
            return
        if self.outbox.full():
            self.close(1013)
            return
        self.outbox.put_nowait(event)

    def close(self, code: int) -> None:
        if self.closing:
            return
        self.closing = True
        while not self.outbox.empty():
            self.outbox.get_nowait()
        self.outbox.put_nowait(code)


@dataclass
class Room:
    id: str
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)
    peers: dict[Label, Peer] = field(default_factory=dict)
    tasks: set[asyncio.Task] = field(default_factory=set)


class Experiment:
    def __init__(self, config: Config, database: Database, agent: Agent | None = None) -> None:
        self.config = config
        self.database = database
        self.agent = agent if agent is not None else SimulatedAgent()
        self.rooms: dict[str, Room] = {}
        self.allocation_lock = asyncio.Lock()
        self.lobby_id: str | None = None

    async def identify(self, token: str | None) -> Participant | None:
        if not token or len(token) != 43 or not token.isascii():
            return None
        async with self.database.session() as db:
            return await db.scalar(
                select(Participant)
                .join(ExperimentRecord, Participant.session_id == ExperimentRecord.id)
                .where(
                    Participant.credential_hash == self.credential_hash(token),
                    ExperimentRecord.phase != "interrupted",
                )
            )

    async def leave_completed(self, participant: Participant) -> bool:
        async with self.database.session() as db:
            phase = await db.scalar(
                select(ExperimentRecord.phase).where(ExperimentRecord.id == participant.session_id)
            )
            if phase != "completed":
                return False
            await db.execute(
                update(Participant)
                .where(Participant.id == participant.id, Participant.credential_hash == participant.credential_hash)
                .values(credential_hash=None)
            )
            await db.commit()
            return True

    async def join(self) -> tuple[Participant, str]:
        token = secrets.token_urlsafe(32)
        async with self.allocation_lock:
            async with self.database.session() as db:
                existing = self.rooms.get(self.lobby_id)
                if existing is not None:
                    async with existing.lock:
                        participant = await db.scalar(
                            select(Participant)
                            .where(
                                Participant.session_id == existing.id,
                                Participant.kind == "human",
                                Participant.joined_at.is_(None),
                            )
                            .order_by(Participant.label)
                            .limit(1)
                        )
                        if participant is not None:
                            self.claim(participant, token)
                            await db.commit()
                            return participant, token

                now = utc_now()
                record = ExperimentRecord(
                    config=self.config.model_dump(mode="json"),
                    phase="waiting", round_number=0, created_at=now,
                )
                db.add(record)
                await db.flush()
                kinds = [slot.type for slot in self.config.participants]
                random.SystemRandom().shuffle(kinds)
                slots = [
                    Participant(
                        session_id=record.id, label=label, kind=kind,
                        joined_at=now if kind == "ai" else None,
                    )
                    for label, kind in zip(LABELS, kinds, strict=True)
                ]
                participant = next(slot for slot in slots if slot.kind == "human")
                self.claim(participant, token)
                db.add_all(slots)
                await db.commit()
                self.rooms[record.id] = Room(record.id)
                self.lobby_id = record.id
                return participant, token

    @staticmethod
    def credential_hash(token: str) -> str:
        return hashlib.sha256(token.encode("ascii")).hexdigest()

    @classmethod
    def claim(cls, participant: Participant, token: str) -> None:
        participant.credential_hash = cls.credential_hash(token)
        participant.joined_at = utc_now()

    async def attach(self, participant: Participant, peer: Peer) -> Room | None:
        room = self.rooms.get(participant.session_id)
        if room is None:
            # Completed records remain readable after their live room has gone away.
            async with self.database.session() as db:
                record = await db.get(ExperimentRecord, participant.session_id)
                if record.phase == "completed":
                    await self.publish(db, record, [peer])
                    return None
                raise ActionError("This session is unavailable. Reopen the experiment to join again.")

        async with room.lock, self.database.session() as db:
            record = await db.get(ExperimentRecord, room.id)
            await self.advance_if_due(db, room, record)
            if record.phase == "completed":
                await self.publish(db, record, [peer])
                return None
            previous = room.peers.get(participant.label)
            if previous is not None:
                previous.close(4409)
            room.peers[participant.label] = peer
            try:
                if record.phase == "waiting":
                    slots = await self.participants(db, room.id)
                    humans = {slot.label for slot in slots if slot.kind == "human"}
                    connected = {label for label, other in room.peers.items() if not other.closing}
                    if humans <= connected:
                        await self.transition(db, room, record, slots=slots)
                        return room
                await self.publish(db, record, [peer])
                return room
            except BaseException:
                if room.peers.get(peer.label) is peer:
                    room.peers.pop(peer.label)
                raise

    async def detach(self, room: Room, peer: Peer) -> None:
        async with room.lock:
            if room.peers.get(peer.label) is peer:
                room.peers.pop(peer.label)

    async def act(self, room: Room, peer: Peer, command: SendMessage | SubmitVote) -> None:
        async with room.lock, self.database.session() as db:
            if room.peers.get(peer.label) is not peer or peer.closing:
                raise ActionError("This connection has been replaced.")
            record = await db.get(ExperimentRecord, room.id)
            now = utc_now()
            await self.advance_if_due(db, room, record, now)
            if isinstance(command, SendMessage):
                await self.add_message(db, room, record, peer.label, command.round, command.text, now)
            else:
                await self.add_vote(db, room, record, peer.label, command.round, command.choice, now)

    async def advance_if_due(self, db, room, record, now=None) -> None:
        if record.deadline is None:
            return
        deadline = record.deadline.replace(tzinfo=UTC)
        if deadline <= (now if now is not None else utc_now()):
            await self.transition(db, room, record)

    async def transition(
        self, db: AsyncSession, room: Room, record: ExperimentRecord,
        *, slots: list[Participant] | None = None,
    ) -> None:
        now = utc_now()
        if record.phase == "waiting":
            record.started_at = now
            record.phase, record.round_number = "discussion", 1
        elif record.phase == "discussion":
            record.phase = "voting"
        elif record.phase == "voting":
            votes = await self.votes(db, room.id, record.round_number)
            by_voter = {vote.voter: vote.selected for vote in votes}
            for label in LABELS:
                if label not in by_voter:
                    db.add(Vote(session_id=room.id, round_number=record.round_number, voter=label))
            if record.round_number == 1:
                record.phase, record.round_number = "discussion", 2
            else:
                result, leaders = elect(by_voter.get(label) for label in LABELS)
                record.phase = "completed"
                record.ended_at = now
                record.winner = result.winner
                record.outcome = {
                    **result.model_dump(),
                    "tie_candidates": leaders if len(leaders) > 1 else [],
                }
        else:
            return

        durations = {
            "discussion": self.config.experiment.discussion_duration_seconds,
            "voting": self.config.experiment.voting_duration_seconds,
        }
        duration = durations.get(record.phase)
        record.deadline = now + timedelta(seconds=duration) if duration is not None else None
        if duration is not None and slots is None:
            slots = await self.participants(db, room.id)
        await db.commit()
        self.cancel_tasks(room)
        if record.deadline is not None:
            self.spawn(room, self.run_deadline(room, record.phase, record.round_number, record.deadline))
            agents = [slot.label for slot in slots or [] if slot.kind == "ai"]
            for label, delay in self.agent_delays(agents, record.phase):
                self.spawn(room, self.run_agent(room, label, record.phase, record.round_number, delay))
        else:
            self.rooms.pop(room.id, None)
            if self.lobby_id == room.id:
                self.lobby_id = None
        await self.publish(db, record, list(room.peers.values()))

    @staticmethod
    def spawn(room: Room, coroutine) -> None:
        task = asyncio.create_task(coroutine)
        room.tasks.add(task)
        task.add_done_callback(room.tasks.discard)

    @staticmethod
    def cancel_tasks(room: Room) -> None:
        current = asyncio.current_task()
        for task in room.tasks - {current}:
            task.cancel()

    async def run_deadline(self, room, phase, round_number, deadline) -> None:
        while True:
            delay = max(0, (deadline - utc_now()).total_seconds())
            await asyncio.sleep(delay)
            try:
                async with room.lock, self.database.session() as db:
                    record = await db.get(ExperimentRecord, room.id)
                    if (record.phase, record.round_number) != (phase, round_number):
                        return
                    await self.advance_if_due(db, room, record)
                    if (record.phase, record.round_number) != (phase, round_number):
                        return
            except Exception:
                logger.error("An experiment deadline could not be processed. Retrying.")
                await asyncio.sleep(0.5)

    def agent_delays(self, labels: list[Label], phase: str) -> list[tuple[Label, float]]:
        settings = self.config.agents
        earliest = settings.response_delay_min_seconds
        latest = settings.response_delay_max_seconds
        if phase != "discussion" or len(labels) != 2:
            return [(label, random.uniform(earliest, latest)) for label in labels]
        first, second = random.sample(labels, 2)
        window = (latest - earliest) * 0.4
        return [
            (first, random.uniform(earliest, earliest + window)),
            (second, random.uniform(latest - window, latest)),
        ]

    async def run_agent(self, room, label, phase, round_number, delay: float) -> None:
        await asyncio.sleep(delay)
        try:
            async with room.lock, self.database.session() as db:
                record = await db.get(ExperimentRecord, room.id)
                now = utc_now()
                await self.advance_if_due(db, room, record, now)
                if (record.phase, record.round_number) != (phase, round_number):
                    return
                context = AgentContext(
                    label, round_number, tuple(await self.history(db, room.id)),
                    tuple(choice for choice in LABELS if self.allowed_vote(label, choice)),
                    perspective_for(room.id, label),
                )
                if phase == "discussion":
                    text = self.agent.discuss(context)
                    if text is not None:
                        text = chat_text.validate_python(text, strict=True)
                        await self.add_message(db, room, record, label, round_number, text, utc_now())
                else:
                    choice = self.agent.vote(context)
                    await self.add_vote(db, room, record, label, round_number, choice, utc_now())
        except ActionError:
            return
        except Exception:
            logger.error("An automated participant action could not be processed.")

    async def add_message(self, db, room, record, label, round_number, text, now) -> None:
        self.require_phase(record, "discussion", round_number, now)
        if "\x00" in text:
            raise ActionError("Remove unsupported characters from the message.")
        try:
            text.encode("utf-8")
        except UnicodeError:
            raise ActionError("Remove unsupported characters from the message.") from None
        message = Message(
            session_id=room.id, sender=label, round_number=round_number, text=text, sent_at=now,
        )
        db.add(message)
        await db.commit()
        event = {"type": "message", "message": self.public_message(message).model_dump()}
        for peer in room.peers.values():
            peer.send(event)

    async def add_vote(self, db, room, record, label, round_number, choice, now) -> None:
        self.require_phase(record, "voting", round_number, now)
        if not self.allowed_vote(label, choice):
            raise ActionError("Choose an eligible player.")
        existing = await self.votes(db, room.id, round_number)
        if any(vote.voter == label for vote in existing):
            raise ActionError("Your vote for this round is already recorded.")
        db.add(Vote(
            session_id=room.id, round_number=round_number,
            voter=label, selected=choice, submitted_at=now,
        ))
        if len(existing) == len(LABELS) - 1:
            await self.transition(db, room, record)
        else:
            await db.commit()
            await self.publish(db, record, list(room.peers.values()))

    def allowed_vote(self, label: Label, choice: Label) -> bool:
        return choice in LABELS and (choice != label or self.config.experiment.allow_self_vote)

    @staticmethod
    def require_phase(record, phase, round_number, now) -> None:
        if (
            record.phase != phase or record.round_number != round_number
            or record.deadline.replace(tzinfo=UTC) <= now
        ):
            raise ActionError("This action is unavailable in the current phase.")

    @staticmethod
    async def participants(db, session_id) -> list[Participant]:
        return list(await db.scalars(select(Participant).where(Participant.session_id == session_id)))

    @staticmethod
    async def votes(db, session_id, round_number) -> list[Vote]:
        return list(await db.scalars(select(Vote).where(
            Vote.session_id == session_id, Vote.round_number == round_number,
        )))

    @staticmethod
    def public_message(message: Message) -> PublicMessage:
        return PublicMessage(
            id=message.id, sender=message.sender, round=message.round_number,
            text=message.text, sent_at=iso_time(message.sent_at),
        )

    async def history(self, db, session_id) -> list[PublicMessage]:
        records = await db.scalars(
            select(Message).where(Message.session_id == session_id).order_by(Message.sent_at, Message.id)
        )
        return [self.public_message(message) for message in records]

    async def publish(self, db, record, peers: list[Peer]) -> None:
        if not peers:
            return
        messages = await self.history(db, record.id)
        votes = {}
        if record.phase == "voting":
            votes = {vote.voter: vote.selected for vote in await self.votes(db, record.id, record.round_number)}
        settings = record.config["experiment"]
        preliminary = None
        if record.round_number > 1 and settings["reveal_intermediate_results"]:
            first_round = await self.votes(db, record.id, 1)
            totals = dict.fromkeys(LABELS, 0)
            for vote in first_round:
                if vote.selected is not None:
                    totals[vote.selected] += 1
            preliminary = Result(winner=None, totals=totals, abstentions=len(LABELS) - sum(totals.values()))
        snapshot = Snapshot(
            you=peers[0].label,
            phase=record.phase,
            round=record.round_number,
            deadline=iso_time(record.deadline) if record.deadline else None,
            server_time=iso_time(utc_now()),
            allow_self_vote=settings["allow_self_vote"],
            messages=messages,
            votes_received=len(votes) if record.phase == "voting" else None,
            your_vote=None,
            preliminary=preliminary,
            result=Result.model_validate(record.outcome) if record.outcome else None,
        ).model_dump()
        for peer in peers:
            peer.send({**snapshot, "you": peer.label, "your_vote": votes.get(peer.label)})

    async def shutdown(self) -> None:
        tasks = [task for room in self.rooms.values() for task in room.tasks]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
