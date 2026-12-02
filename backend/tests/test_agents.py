import re
from itertools import permutations

import pytest

from app.agents import AgentContext, LENSES, SimulatedAgent, novel_message, perspective_for
from app.schemas import LABELS, PublicMessage, chat_text


def append(history, sender, round_number, text):
    history.append(PublicMessage(
        id=str(len(history)), sender=sender, round=round_number, text=text,
        sent_at="2026-01-01T10:00:00+00:00",
    ))


def context(player, round_number, history, perspective, *, self_vote=False):
    choices = tuple(label for label in LABELS if self_vote or label != player)
    return AgentContext(player, round_number, tuple(history), choices, perspective)


def test_perspectives_are_unique_in_a_room_and_vary_across_rooms():
    assignments = [tuple(perspective_for(str(room), player) for player in LABELS) for room in range(12)]
    assert all(set(assignment) == set(LENSES) for assignment in assignments)
    assert len(set(assignments)) > 1


def test_new_player_name_and_intro_do_not_make_a_repeated_question_novel():
    history = []
    append(history, "C", 1, "Player A, that's a useful point. "
           "What would a clear explanation of a difficult decision look like?")
    repeated = ("Player B, that makes sense. "
                "What would a clear explanation of a difficult decision look like?")
    alternative = "I'd ask them to name the assumption most likely to change their mind."
    assert novel_message([repeated, alternative], tuple(history)) == alternative


@pytest.mark.parametrize(("first", "second"), permutations(LENSES, 2))
def test_two_agents_build_on_the_same_dialogue_without_echoing(monkeypatch, first, second):
    monkeypatch.setattr("app.agents.randbelow", lambda _: 1)
    agent = SimulatedAgent()
    history = []
    append(history, "A", 1, "I want someone who hears everyone, even when the group disagrees.")
    outputs = []
    for round_number, seats in ((1, ("B", "C")), (2, ("C", "B"))):
        if round_number == 2:
            append(history, "A", 2, "I would vote for Player C because they made a practical suggestion. "
                   "How would you make the choice if we hit a deadline?")
        for seat in seats:
            reply = agent.discuss(context(seat, round_number, history, first if seat == "B" else second))
            assert reply and chat_text.validate_python(reply) == reply and len(reply) < 280
            append(history, seat, round_number, reply)
            outputs.append(reply)
    normalized = [re.sub(r"\bPlayer [ABC]\b", "Player", text).casefold() for text in outputs]
    assert len(set(normalized)) == 4
    questions = [sentence.strip() for text in normalized for sentence in re.findall(r"[^.!?]+\?", text)]
    assert len(set(questions)) == len(questions)
    assert outputs[2].startswith("I could take the role.")
    assert "Player C" in outputs[3]


def test_final_discussion_uses_the_first_round_even_if_no_one_has_posted_yet(monkeypatch):
    monkeypatch.setattr("app.agents.randbelow", lambda _: 1)
    history = []
    append(history, "A", 1, "We should give quieter people a chance before anyone calls a vote.")
    append(history, "C", 1, "A deadline and a clear plan would help us follow through.")
    reply = SimulatedAgent().discuss(context("B", 2, history, "inclusion"))
    assert reply.startswith("I'd back Player A.")
    assert "objection" in reply


def test_agent_can_answer_a_question_and_volunteer_when_asked(monkeypatch):
    monkeypatch.setattr("app.agents.randbelow", lambda _: 1)
    history = []
    append(history, "A", 1, "What should we do if the evidence points in two different directions?")
    agent = SimulatedAgent()
    reply = agent.discuss(context("B", 1, history, "execution"))
    assert "compare the strongest reason" in reply
    append(history, "C", 1, "Is anyone willing to take the role?")
    volunteer = agent.discuss(context("B", 1, history, "execution"))
    assert volunteer.startswith("I can take the role")
    assert "stopping point" in volunteer


def test_vote_follows_a_public_change_of_mind_and_ignores_questions_and_negation():
    agent = SimulatedAgent()
    history = []
    append(history, "A", 1, "I'd back Player B because they asked us to compare the sources.")
    append(history, "B", 1, "I can check the evidence.")
    assert agent.vote(context("C", 1, history, "evidence")) == "B"
    append(history, "A", 2, "I don't support Player B now. I checked the evidence and compared the sources.")
    append(history, "B", 2, "Would you vote for Player B if I had more time?")
    append(history, "C", 2, "I'd vote for Player A. They found the better source.")
    assert agent.vote(context("C", 2, history, "evidence")) == "A"


def test_latest_peer_endorsement_belongs_to_its_target_in_a_multi_player_sentence():
    history = []
    append(history, "A", 1, "I would vote for Player B.")
    append(history, "A", 2, "I wouldn't vote for Player B, but I'd now back Player C after what Player B said.")
    append(history, "B", 2, "Should I vote for Player B?")
    assert SimulatedAgent().vote(context("B", 2, history, "execution", self_vote=True)) == "C"


def test_final_vote_prefers_a_new_perspective_match_but_keeps_useful_first_round_evidence():
    agent = SimulatedAgent()
    history = []
    append(history, "A", 1, "I'd check the evidence and explain any uncertainty.")
    append(history, "B", 1, "I'd pick a deadline and name a first step.")
    assert agent.vote(context("C", 2, history, "evidence")) == "A"
    assert agent.vote(context("C", 2, history, "execution")) == "B"
    append(history, "B", 2, "I would compare sources and explain my reasons before we choose.")
    assert agent.vote(context("C", 2, history, "evidence")) == "B"


@pytest.mark.parametrize("reverse", [False, True])
def test_agent_considers_a_new_plan_even_when_its_author_withdraws_a_nomination(reverse):
    history = []
    append(history, "C", 1, "I'd compare our sources, let quieter people speak, then set a deadline.")
    append(history, "A", 1, "I'd back Player C for their practical plan.")
    append(history, "B", 1, LENSES["inclusion"].question)
    turns = [
        ("C", "I'd vote for Player A this time. Their plan for hearing objections seems fair."),
        ("A", "I don't support Player C anymore. I'd ask for objections before comparing sources."),
    ]
    for label, text in reversed(turns) if reverse else turns:
        append(history, label, 2, text)
    agent = SimulatedAgent()
    reply = agent.discuss(context("B", 2, history, "inclusion"))
    assert reply.startswith("I'd back Player A.")
    append(history, "B", 2, reply)
    assert agent.vote(context("B", 2, history, "inclusion")) == "A"


def test_vote_uses_only_eligible_choices():
    history = []
    append(history, "A", 1, "I'd vote for Player C because they're fair.")
    append(history, "B", 1, "I still support Player C.")
    agent = SimulatedAgent()
    assert agent.vote(context("C", 1, history, "inclusion", self_vote=True)) == "C"
    assert agent.vote(context("C", 1, history, "inclusion")) in ("A", "B")
    assert agent.vote(context("C", 1, [], "inclusion", self_vote=True)) in ("A", "B")
