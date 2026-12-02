import re
from collections import Counter
from dataclasses import dataclass
from random import Random
from secrets import choice, randbelow
from typing import Literal, Protocol, cast

from .schemas import LABELS, Label, PublicMessage, Round

Perspective = Literal["evidence", "inclusion", "execution"]


@dataclass(frozen=True)
class Lens:
    pattern: str
    topic: str
    opinion: str
    practice: str
    role_plan: str
    question: str
    final_check: str


LENSES: dict[Perspective, Lens] = {
    "evidence": Lens(
        r"\b(?:evidence|facts?|sources?|reason(?:ing|s)?|explain\w*|verif\w*|uncertain\w*|compare\w*)\b",
        "checking the evidence",
        "I'd give more weight to someone who can say what would change their mind.",
        "compare the strongest reason for each option and say where I'm unsure",
        "separate what we know from what we're guessing, then explain my choice",
        "What evidence would be strong enough to make you change your choice?",
        "If the evidence is thin, I'd want our choice to be able to say which assumption they're relying on.",
    ),
    "inclusion": Lens(
        r"\b(?:listen\w*|hear\w*|fair\w*|bias\w*|impartial\w*|neutral\w*|everyone|quieter|"
        r"minority|includ\w*|each person|equal\w*|different views|interrupt\w*|disagree\w*|objection\w*)\b",
        "hearing different views",
        "I'd trust someone who can restate a view they disagree with before making the call.",
        "give each person a chance to raise an objection and check I've understood it",
        "ask anyone who disagrees what we'd miss by going ahead, then explain my choice",
        "How should the person handle a concern only one of us raises?",
        "I'd pick someone who can say which objection was hardest to resolve, even if they end up overruling it.",
    ),
    "execution": Lens(
        r"\b(?:decisive\w*|deadline\w*|timelimit\w*|time limit|short on time|time runs out|"
        r"time is tight|quick\w*|practical\w*|clear plan|first step|experience\w*|"
        r"responsib\w*|organi[sz]\w*|leadership|trade[- ]?offs?)\b",
        "making a workable call",
        "I'd look for someone who knows when we have enough to make a call and move on.",
        "set a stopping point, then pick an option the group can actually carry out",
        "start with a small step we can reverse if we've missed something",
        "What would you do if time ran out before we agreed?",
        "I'd use a simple test for the final choice. Could they name the first step they'd take once the discussion ends?",
    ),
}

CLAUSES = re.compile(r"(?<=[.!?;])\s+|[\r\n;]+|,\s*(?:but|however|instead)\s+", re.IGNORECASE)
PREFERENCE = re.compile(
    r"\b(?:i(?:\s+(?P<withdrawal>would not|wouldn't|do not|don't|no longer)"
    r"|(?:'d|'m| would| will| am)?(?: now| still)?)\s+"
    r"(?:vote for|back|support|nominate|prefer|pick|choose|lean(?:ing)? (?:towards?|to))\s+"
    r"|my (?:vote is for|pick is)\s+)player\s+(?P<label>[abc])\b",
)
VOLUNTEER_REQUEST = re.compile(
    r"\b(?:any volunteers|anyone (?:want to|willing to) (?:take|lead|be)|"
    r"who (?:wants to|can|would like to) (?:take the role|be (?:the )?decision maker|volunteer))\b",
)
VOLUNTEER = re.compile(r"\bi (?:can|could|will|would) (?:take (?:the|this) role|be (?:the )?decision maker|volunteer)\b")
ATTRIBUTION = re.compile(r"^\s*(?:they|their|because|since)\b")
PLAYER = re.compile(r"\bplayer\s+[abc]\b")
WORDS = re.compile(r"[a-z]+")
COMMON_WORDS = frozenset("a an and are as at be can for how i if in is it of on or that the their them they this to we what who would you your".split())


def perspective_for(room_id: str, player: Label) -> Perspective:
    # Stable in a room and independent of the public player label across rooms.
    return Random(room_id).sample(tuple(LENSES), len(LENSES))[LABELS.index(player)]


@dataclass(frozen=True)
class AgentContext:
    player: Label
    round: Round
    messages: tuple[PublicMessage, ...]
    allowed_choices: tuple[Label, ...]
    perspective: Perspective


class Agent(Protocol):
    def discuss(self, context: AgentContext) -> str | None: ...
    def vote(self, context: AgentContext) -> Label: ...


@dataclass(frozen=True)
class Turn:
    message: PublicMessage
    topics: tuple[Perspective, ...]
    stated_topics: tuple[Perspective, ...]
    contributions: tuple[Perspective, ...]
    positions: tuple[tuple[Label, bool], ...]


def topics_in(text: str) -> tuple[Perspective, ...]:
    return tuple(topic for topic, lens in LENSES.items() if re.search(lens.pattern, text))


def read_turn(message: PublicMessage) -> Turn:
    text = message.text.lower().replace("’", "'")
    statements = [clause for clause in CLAUSES.split(text) if not clause.rstrip().endswith("?")]
    preferences = [(clause, tuple(PREFERENCE.finditer(clause))) for clause in statements]
    positions = tuple(
        (cast(Label, match["label"].upper()), match["withdrawal"] is None)
        for _, matches in preferences
        for match in matches
    )
    own_contributions = " ".join(
        clause for clause, matches in preferences
        if not matches and not (positions and ATTRIBUTION.match(clause))
    )
    return Turn(
        message,
        topics_in(text),
        topics_in(" ".join(statements)),
        topics_in(own_contributions),
        positions,
    )


def public_preferences(turns: list[Turn]) -> dict[Label, tuple[Label, Turn]]:
    preferences: dict[Label, tuple[Label, Turn]] = {}
    for turn in turns:
        speaker = turn.message.sender
        for target, supports in turn.positions:
            if supports:
                preferences.pop(speaker, None)
                preferences[speaker] = (target, turn)
            elif speaker in preferences and preferences[speaker][0] == target:
                del preferences[speaker]
    return preferences


def topic_of(topics: tuple[Perspective, ...], preferred: Perspective) -> Perspective:
    if preferred in topics:
        return preferred
    return topics[0]


def fingerprints(text: str) -> set[frozenset[str]]:
    body = PLAYER.sub("", text.lower())
    whole = frozenset(WORDS.findall(body)) - COMMON_WORDS
    sentences = [frozenset(WORDS.findall(clause)) - COMMON_WORDS for clause in CLAUSES.split(body)]
    return {whole, *(sentence for sentence in sentences if len(sentence) >= 5)}


def novel_message(candidates: list[str], history: tuple[PublicMessage, ...]) -> str | None:
    previous = {part for message in history for part in fingerprints(message.text)}
    for candidate in candidates:
        if not any(
            part == used or (len(part) >= 5 and len(part & used) / len(part | used) >= 0.72)
            for part in fingerprints(candidate)
            for used in previous
        ):
            return candidate
    return None


class SimulatedAgent:
    def discuss(self, context: AgentContext) -> str | None:
        own = LENSES[context.perspective]
        turns = [read_turn(message) for message in context.messages]
        others = [turn for turn in turns if turn.message.sender != context.player]
        current = [turn for turn in others if turn.message.round == context.round]
        previous = [turn for turn in turns if turn.message.round < context.round]
        cue = next((turn for turn in reversed(current) if turn.topics), None)
        earlier = next((turn for turn in reversed(previous) if turn.topics), None)
        preferences = public_preferences(others)
        nominations = [(target, turn) for target, turn in preferences.values() if target != turn.message.sender]
        nominated_by = next(
            (turn for target, turn in reversed(nominations) if target == context.player
             and (turn.message.round == context.round or cue is None)),
            None,
        )
        candidates: list[str] = []
        if nominated_by:
            candidates.append(f"I could take the role. I'd {own.role_plan}.")
        asking_for_volunteers = any(VOLUNTEER_REQUEST.search(turn.message.text.lower()) for turn in current)
        has_volunteer = any(VOLUNTEER.search(turn.message.text.lower()) for turn in turns)
        if not has_volunteer and (asking_for_volunteers or (
            cue is not None and context.perspective in cue.topics and not nominations and randbelow(5) == 0
        )):
            candidates.append(f"I can take the role if that helps. I'd {own.practice}.")

        if nominations:
            target, nomination = nominations[-1]
            if target != context.player and nomination.message.round == context.round:
                if nomination.stated_topics:
                    case = LENSES[topic_of(nomination.stated_topics, context.perspective)].topic
                    candidates.append(f"I see why you'd back Player {target} if {case} is the priority. {own.question}")
                else:
                    candidates.append(f"What tipped it toward Player {target} for you? {own.opinion}")

        if context.round == 2:
            # Turn a stated criterion into a final choice or a concrete test.
            candidate = next(
                (turn for turn in reversed(others)
                 if turn.message.sender in context.allowed_choices
                 and context.perspective in turn.contributions),
                None,
            )
            if candidate:
                candidates.append(
                    f"I'd back Player {candidate.message.sender}. Their point about {own.topic} matters. "
                    f"{own.final_check}"
                )
            if earlier:
                earlier_lens = LENSES[topic_of(earlier.topics, context.perspective)]
                if cue and (new_topic := topic_of(cue.topics, context.perspective)) not in earlier.topics:
                    candidates.append(
                        f"We talked about {earlier_lens.topic} earlier. "
                        f"I'd also weigh {LENSES[new_topic].topic} before choosing. {own.final_check}"
                    )
                candidates.append(f"We talked about {earlier_lens.topic} in the first round. {own.final_check}")
            candidates.append(own.final_check)

        if cue:
            lens = LENSES[topic_of(cue.topics, context.perspective)]
            if cue.message.text.rstrip().endswith("?"):
                candidates.append(f"I'd {lens.practice}.")
            elif lens is own:
                candidates.append(f"{own.opinion} {own.question}")
            else:
                candidates.append(f"{own.opinion} How would you balance that with {lens.topic}?")
        candidates.extend((own.opinion, own.question, f"I'd {own.practice}.", own.final_check))
        return novel_message(candidates, context.messages)

    def vote(self, context: AgentContext) -> Label:
        turns = [read_turn(message) for message in context.messages]
        contributions: dict[tuple[Label, Perspective], int] = {}
        scores: Counter[Label] = Counter()
        for turn in turns:
            speaker = turn.message.sender
            if speaker == context.player:
                continue
            for topic in turn.contributions:
                key = (speaker, topic)
                weight = (2 if turn.message.round == context.round else 1) + (topic == context.perspective)
                contributions[key] = max(contributions.get(key, 0), weight)
        for (speaker, _), weight in contributions.items():
            scores[speaker] += weight
        for speaker, (target, turn) in public_preferences(turns).items():
            if speaker == target:
                continue
            recent = turn.message.round == context.round
            if speaker == context.player:
                scores[target] += 7 if recent else 2
            else:
                scores[target] += (4 if recent else 2) + bool(turn.stated_topics)
        # A self-vote needs some evidence of support. With no signal, pick a peer.
        eligible = [label for label in context.allowed_choices if label != context.player or scores[label] > 0]
        best = max(scores[label] for label in eligible)
        return choice([label for label in eligible if scores[label] == best])
