from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, TypeAdapter, field_validator

LABELS = ("A", "B", "C")
Label = Literal["A", "B", "C"]
Round = Literal[1, 2]
PublicPhase = Literal["waiting", "discussion", "voting", "completed"]
MAX_MESSAGE_LENGTH = 500
ChatText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_MESSAGE_LENGTH)
]
chat_text = TypeAdapter(ChatText)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    round: Round

    @field_validator("round", mode="before")
    @classmethod
    def validate_round(cls, value):
        if type(value) is not int:
            raise ValueError("the round must be an integer")
        return value


class SendMessage(Command):
    type: Literal["send_message"]
    text: ChatText


class SubmitVote(Command):
    type: Literal["submit_vote"]
    choice: Label


command = TypeAdapter(Annotated[SendMessage | SubmitVote, Field(discriminator="type")])


class PublicMessage(BaseModel):
    id: str
    sender: Label
    round: Round
    text: str
    sent_at: str


class Result(BaseModel):
    winner: Label | None
    totals: dict[Label, int]
    abstentions: int


class Snapshot(BaseModel):
    type: Literal["snapshot"] = "snapshot"
    you: Label
    phase: PublicPhase
    round: Literal[0, 1, 2]
    server_time: str
    deadline: str | None
    allow_self_vote: bool
    messages: list[PublicMessage]
    votes_received: int | None
    your_vote: Label | None
    preliminary: Result | None
    result: Result | None
