from collections.abc import Iterable
from secrets import choice

from .schemas import LABELS, Result


def elect(selections: Iterable[str | None]) -> tuple[Result, list[str]]:
    totals = dict.fromkeys(LABELS, 0)
    abstentions = 0
    for selected in selections:
        if selected is None:
            abstentions += 1
        else:
            totals[selected] += 1
    highest = max(totals.values())
    leaders = [label for label, count in totals.items() if count == highest and count > 0]
    winner = choice(leaders) if leaders else None
    return Result(winner=winner, totals=totals, abstentions=abstentions), leaders
