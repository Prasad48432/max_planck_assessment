from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class SettingsModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ExperimentSettings(SettingsModel):
    rounds: Literal[2]
    discussion_duration_seconds: Annotated[float, Field(gt=0, le=3600)]
    voting_duration_seconds: Annotated[float, Field(gt=0, le=3600)]
    reveal_intermediate_results: bool
    allow_self_vote: bool


class ParticipantSlot(SettingsModel):
    type: Literal["human", "ai"]


class AgentSettings(SettingsModel):
    provider: Literal["simulated"]
    response_delay_min_seconds: Annotated[float, Field(gt=0, le=3600)]
    response_delay_max_seconds: Annotated[float, Field(gt=0, le=3600)]


class Config(SettingsModel):
    experiment: ExperimentSettings
    participants: Annotated[list[ParticipantSlot], Field(min_length=3, max_length=3)]
    agents: AgentSettings

    @model_validator(mode="after")
    def validate_condition(self) -> Self:
        humans = sum(slot.type == "human" for slot in self.participants)
        if not humans:
            raise ValueError("at least one participant slot must be human")
        if self.agents.response_delay_min_seconds > self.agents.response_delay_max_seconds:
            raise ValueError("the minimum agent delay must not exceed the maximum")
        shorter_phase = min(
            self.experiment.discussion_duration_seconds,
            self.experiment.voting_duration_seconds,
        )
        if humans < 3 and self.agents.response_delay_max_seconds >= shorter_phase:
            raise ValueError("the maximum agent delay must be shorter than both phase durations")
        return self


def load_config(path: Path) -> Config:
    try:
        return Config.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
    except (OSError, ValueError, yaml.YAMLError) as exc:
        raise RuntimeError(f"Invalid experiment configuration in {path}: {exc}") from exc
