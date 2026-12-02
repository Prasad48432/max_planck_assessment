import re
from collections import Counter
from dataclasses import dataclass
from secrets import choice
from typing import Protocol

from .schemas import Label, PublicMessage, Round

CRITERIA = {
    "listening": r"listen|understand|hear|everyone|include|different views",
    "fairness": r"fair|neutral|bias|impartial|equal",
    "reasoning": r"reason|explain|evidence|trade.?off|logic|clear",
    "decisiveness": r"decisive|quick|decide|time|efficient",
    "experience": r"experience|lead|responsib|organize|organise",
}
MENTION = re.compile(r"\bplayer\s+([abc])\b", re.IGNORECASE)
ENDORSEMENT = re.compile(r"\b(?:support|favor|favour|trust|pick|choose|elect|vote for|would back)\b")


@dataclass(frozen=True)
class AgentContext:
    player: Label
    round: Round
    messages: tuple[PublicMessage, ...]
    allowed_choices: tuple[Label, ...]


class Agent(Protocol):
    def discuss(self, context: AgentContext) -> str: ...
    def vote(self, context: AgentContext) -> Label: ...


class SimulatedAgent:
    def discuss(self, context: AgentContext) -> str:
        others = [message for message in context.messages if message.sender != context.player]
        current = [message for message in others if message.round == context.round]
        for message in reversed(current or others):
            for criterion, pattern in CRITERIA.items():
                if re.search(pattern, message.text.lower()):
                    return self.respond_to(message.sender, criterion)
            targets = [target.upper() for target in MENTION.findall(message.text)]
            if targets:
                return (
                    f"Player {message.sender}, what makes Player {targets[0]} "
                    "a good fit for the decision?"
                )
        if current:
            return (
                f"Player {current[-1].sender}, what quality would most influence "
                "your choice of Decision Maker?"
            )
        if context.round == 2:
            return "Before the final vote, what has each of us heard that might change our choice?"
        return choice((
            "I would look for someone who can explain a decision clearly. What matters most to you?",
            "I think the Decision Maker should come to a fair decision after hearing everyone.",
            "I would like to know how each of us would handle a decision when the group disagrees.",
        ))

    def vote(self, context: AgentContext) -> Label:
        scores: Counter[str] = Counter()
        endorsements = set()
        contributions = set()
        for message in context.messages:
            if message.round != context.round or message.sender == context.player:
                continue
            text = message.text.lower()
            for criterion, pattern in CRITERIA.items():
                if re.search(pattern, text):
                    contributions.add((message.sender, criterion))
            if ENDORSEMENT.search(text):
                for target in MENTION.findall(text):
                    label = target.upper()
                    if label != message.sender:
                        endorsements.add((message.sender, label))
        for sender, _criterion in contributions:
            scores[sender] += 1
        for _sender, target in endorsements:
            scores[target] += 2
        allowed = context.allowed_choices
        best_score = max(scores[label] for label in allowed)
        return choice([label for label in allowed if scores[label] == best_score])

    @staticmethod
    def respond_to(sender: Label, criterion: str) -> str:
        follow_ups = {
            "listening": "How should the Decision Maker handle views that only one person holds?",
            "fairness": "What could the Decision Maker do to give each view equal weight?",
            "reasoning": "What would a clear explanation of a difficult decision look like?",
            "decisiveness": "How much time should the Decision Maker spend looking for agreement?",
            "experience": "What sort of experience would help most with this role?",
        }
        return f"Player {sender}, that's a useful point about {criterion}. {follow_ups[criterion]}"
