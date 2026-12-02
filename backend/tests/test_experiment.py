import json
import sqlite3
import time
from contextlib import ExitStack
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from app import election
from app.agents import AgentContext, SimulatedAgent
from app.config import Config, load_config
from app.main import create_app
from app.schemas import LABELS, PublicMessage, command
from app.websocket import COOKIE

ORIGIN = "http://testserver"


def settings(humans=3, **experiment):
    return {
        "experiment": {
            "rounds": 2, "discussion_duration_seconds": 1.0,
            "voting_duration_seconds": 0.9, "allow_self_vote": True,
            "reveal_intermediate_results": False, **experiment,
        },
        "participants": [{"type": "human"}] * humans + [{"type": "ai"}] * (3 - humans),
        "agents": {
            "provider": "simulated",
            "response_delay_min_seconds": 0.2, "response_delay_max_seconds": 0.35,
        },
    }


@pytest.mark.parametrize("humans", [1, 2, 3])
def test_valid_conditions(humans):
    config = Config.model_validate(settings(humans))
    assert sum(slot.type == "human" for slot in config.participants) == humans


@pytest.mark.parametrize(("section", "changes", "message"), [
    ("participants", [{"type": "human"}], "at least 3"),
    ("participants", [{"type": "ai"}] * 3, "at least one"),
    ("participants", [{"type": "other"}] * 3, "Input should be"),
    ("experiment", {"rounds": 3}, "Input should be 2"),
    ("experiment", {"discussion_duration_seconds": 0}, "greater than 0"),
    ("experiment", {"voting_duration_seconds": 0.1}, "shorter"),
    ("agents", {"provider": "remote"}, "simulated"),
    ("agents", {"response_delay_min_seconds": 0.5}, "minimum agent delay"),
])
def test_invalid_conditions(section, changes, message):
    data = settings(1)
    if isinstance(changes, list):
        data[section] = changes
    else:
        data[section].update(changes)
    with pytest.raises(ValidationError, match=message):
        Config.model_validate(data)


def test_repository_config():
    config_path = Path(__file__).resolve().parents[2] / "config.yml"
    assert load_config(config_path).experiment.rounds == 2


@pytest.mark.parametrize("payload", [
    {"type": "send_message", "round": 1, "text": "   "},
    {"type": "send_message", "round": 1, "text": "x" * 501},
    {"type": "send_message", "round": True, "text": "hello"},
    {"type": "submit_vote", "round": 1, "choice": "D"},
    {"type": "submit_vote", "round": 1, "choice": "B", "voter": "C"},
])
def test_invalid_actions(payload):
    with pytest.raises(ValidationError):
        command.validate_python(payload)


def test_election_selects_the_leader():
    result, leaders = election.elect(["B", "B", "A"])
    assert result.winner == "B"
    assert result.totals == {"A": 1, "B": 2, "C": 0}
    assert result.abstentions == 0
    assert leaders == ["B"]


def test_tie_passes_only_joint_leaders_to_uniform_selection(monkeypatch):
    def pick(candidates):
        assert candidates == ["A", "B"]
        return "B"

    monkeypatch.setattr(election, "choice", pick)
    result, leaders = election.elect(["A", None, "B"])
    assert result.winner == "B"
    assert result.abstentions == 1
    assert leaders == ["A", "B"]


def test_agent_uses_context_and_votes_for_an_eligible_player():
    agent = SimulatedAgent()
    context = AgentContext("A", 2, (
        PublicMessage(
            id="m1", sender="B", round=2, text="Evidence matters when explaining a decision.",
            sent_at="2026-01-01T10:00:00+00:00",
        ),
    ), ("B", "C"))
    assert "reasoning" in agent.discuss(context)
    assert "Player B" in agent.discuss(context)
    assert agent.vote(context) == "B"


def app_for(tmp_path, humans=3, **overrides):
    database = tmp_path / "test.sqlite3"
    app = create_app(Config.model_validate(settings(humans, **overrides)), f"sqlite+aiosqlite:///{database}")
    return app, database


def join(client, cookie=None):
    headers = {"origin": ORIGIN, "cookie": cookie or ""}
    response = client.post("/api/join", headers=headers)
    assert response.status_code == 200
    assert set(response.json()) == {"you"}
    if cookie is None:
        assert "httponly" in response.headers["set-cookie"].lower()
        assert "samesite=strict" in response.headers["set-cookie"].lower()
        cookie = f"{COOKIE}={response.cookies[COOKIE]}"
    else:
        assert "set-cookie" not in response.headers
    return response.json()["you"], cookie


def connection(client, cookie, origin=ORIGIN):
    return client.websocket_connect("/api/events", headers={"cookie": cookie, "origin": origin})


def snapshot(socket, phase, round_number, *, votes=None):
    for _ in range(20):
        event = socket.receive_json()
        if (
            event["type"] == "snapshot"
            and (event["phase"], event["round"]) == (phase, round_number)
            and (votes is None or event["votes_received"] == votes)
        ):
            return event
    pytest.fail(f"Expected {phase} round {round_number}")


def vote(socket, round_number, choice):
    socket.send_json({"type": "submit_vote", "round": round_number, "choice": choice})


def message(socket, round_number, text):
    socket.send_json({"type": "send_message", "round": round_number, "text": text})


def receive_event(socket, event_type, *, sender=None):
    for _ in range(10):
        event = socket.receive_json()
        if event["type"] == event_type and (sender is None or event["message"]["sender"] == sender):
            return event
    pytest.fail(f"Expected {event_type}")


def assert_public(value):
    forbidden = {
        "participant_type", "kind", "credential_hash", "credential", "token",
        "provider", "model", "config", "participants", "voter", "selected", "tie_candidates",
    }
    if isinstance(value, dict):
        assert not forbidden.intersection(value)
        for item in value.values():
            assert_public(item)
    if isinstance(value, list):
        for item in value:
            assert_public(item)


@pytest.mark.parametrize("humans", [1, 2, 3])
def test_full_experiment(tmp_path, humans):
    app, database = app_for(tmp_path, humans, discussion_duration_seconds=1.2)
    with TestClient(app) as client, ExitStack() as stack:
        assert client.get("/api/health").json() == {"status": "ok"}
        participants = [join(client) for _ in range(humans)]
        sockets = []
        for index, (_, cookie) in enumerate(participants):
            sockets.append(stack.enter_context(connection(client, cookie)))
            if index < humans - 1:
                waiting = snapshot(sockets[-1], "waiting", 0)
                assert waiting["deadline"] is None
                assert waiting["votes_received"] is None
                assert_public(waiting)
        for socket, (label, _) in zip(sockets, participants, strict=True):
            state = snapshot(socket, "discussion", 1)
            assert state["you"] == label
            assert state["deadline"] > state["server_time"]
            assert_public(state)

        assert len({label for label, _ in participants}) == humans
        lead = sockets[0]
        label = participants[0][0]
        vote(lead, 1, label)
        receive_event(lead, "error")
        message(lead, 1, "Fairness matters. <b>All views</b> deserve consideration.")
        event = receive_event(lead, "message", sender=label)
        assert event["message"]["text"].endswith("<b>All views</b> deserve consideration.")
        assert event["message"]["sender"] == label

        for round_number in (1, 2):
            if round_number == 2:
                for socket in sockets:
                    state = snapshot(socket, "discussion", 2)
                    assert state["preliminary"] is None
                    assert any(msg["round"] == 1 for msg in state["messages"])
                message(lead, 2, "What evidence would matter in the final choice?")
            for socket in sockets:
                snapshot(socket, "voting", round_number)
            message(lead, round_number, "This message should never be saved")
            receive_event(lead, "error")
            vote(lead, round_number, "D")
            receive_event(lead, "error")
            if round_number == 2:
                vote(lead, 1, label)
                assert "current phase" in receive_event(lead, "error")["message"]
            for socket in sockets:
                vote(socket, round_number, label)

        completed = [snapshot(socket, "completed", 2) for socket in sockets]
        assert completed[0]["result"]["abstentions"] == 0
        assert all(state["result"] == completed[0]["result"] for state in completed)
        for state in completed:
            assert state["your_vote"] is None
            assert_public(state)

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM experiment_sessions").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM participants").fetchone()[0] == 3
        assert db.execute("SELECT COUNT(*) FROM votes WHERE submitted_at IS NOT NULL").fetchone()[0] == 6
        assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 2 + 2 * (3 - humans)
        saved = db.execute("SELECT winner, outcome FROM experiment_sessions").fetchone()
        assert saved[0] == completed[0]["result"]["winner"]
        assert json.loads(saved[1])["totals"] == completed[0]["result"]["totals"]
        assert db.execute("SELECT COUNT(*) FROM participants WHERE length(credential_hash)=64").fetchone()[0] == humans


def test_leave_completed_revokes_only_the_current_participant(tmp_path):
    app, database = app_for(tmp_path, humans=2)
    with TestClient(app) as client, ExitStack() as stack:
        label, cookie = join(client)
        other_label, other_cookie = join(client)
        headers = {"origin": ORIGIN, "cookie": cookie}
        assert client.post("/api/leave", headers=headers).status_code == 409
        lead = stack.enter_context(connection(client, cookie))
        snapshot(lead, "waiting", 0)
        other = stack.enter_context(connection(client, other_cookie))
        snapshot(lead, "discussion", 1)
        assert client.post("/api/leave", headers=headers).status_code == 409
        message(lead, 1, "Fairness and evidence matter.")
        for round_number in (1, 2):
            for socket in (lead, other):
                snapshot(socket, "voting", round_number)
                vote(socket, round_number, label)
        completed = snapshot(lead, "completed", 2)

        assert client.get("/api/participant", headers=headers).json() == {"you": label}
        with connection(client, cookie) as resumed:
            restored = snapshot(resumed, "completed", 2)
            assert restored["result"] == completed["result"]
            assert restored["messages"] == completed["messages"]
        response = client.post("/api/leave", headers={**headers, "origin": "http://elsewhere.test"})
        assert response.status_code == 403

        left = client.post("/api/leave", headers=headers)
        assert left.status_code == 204
        assert left.content == b""
        assert left.headers["cache-control"] == "no-store"
        deletion = left.headers["set-cookie"].lower()
        assert all(part in deletion for part in ("max-age=0", "path=/api", "httponly", "samesite=strict"))
        assert client.get("/api/participant", headers=headers).status_code == 401
        assert client.post("/api/leave", headers=headers).status_code == 401
        with connection(client, cookie) as revoked, pytest.raises(WebSocketDisconnect) as error:
            revoked.receive_json()
        assert error.value.code == 4401
        with connection(client, other_cookie) as resumed:
            assert snapshot(resumed, "completed", 2)["you"] == other_label

        _, fresh_cookie = join(client)
        assert fresh_cookie != cookie
        with connection(client, fresh_cookie) as fresh:
            assert snapshot(fresh, "waiting", 0)["messages"] == []

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM experiment_sessions").fetchone()[0] == 2
        result = db.execute("SELECT outcome FROM experiment_sessions WHERE phase = 'completed'").fetchone()
        assert json.loads(result[0])["totals"] == completed["result"]["totals"]
        assert db.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == len(completed["messages"])
        assert db.execute("SELECT COUNT(*) FROM votes").fetchone()[0] == 6
        assert db.execute(
            "SELECT COUNT(*) FROM participants WHERE joined_at IS NOT NULL AND credential_hash IS NULL AND kind = 'human'"
        ).fetchone()[0] == 1


def test_vote_is_immutable_and_private_and_self_vote_can_be_disabled(tmp_path):
    app, database = app_for(tmp_path, allow_self_vote=False)
    with TestClient(app) as client, ExitStack() as stack:
        participants = [join(client) for _ in LABELS]
        sockets = [stack.enter_context(connection(client, cookie)) for _, cookie in participants]
        for socket in sockets:
            snapshot(socket, "voting", 1)
        label, target, other = (participant[0] for participant in participants)
        vote(sockets[0], 1, label)
        assert "eligible" in sockets[0].receive_json()["message"]
        vote(sockets[0], 1, target)
        vote(sockets[0], 1, other)
        assert snapshot(sockets[0], "voting", 1, votes=1)["your_vote"] == target
        rejected = sockets[0].receive_json()
        assert "already recorded" in rejected["message"]
        observed = snapshot(sockets[1], "voting", 1, votes=1)
        assert observed["your_vote"] is None
        assert_public(observed)
        vote(sockets[1], 1, label)
        vote(sockets[2], 1, label)
        for socket in sockets:
            snapshot(socket, "discussion", 2)

    with sqlite3.connect(database) as db:
        original = db.execute(
            "SELECT selected FROM votes WHERE voter = ? AND round_number = 1", (label,),
        ).fetchall()
        assert original == [(target,)]


def test_waits_for_connected_seats_and_isolates_rooms_and_reconnections(tmp_path):
    app, database = app_for(tmp_path, discussion_duration_seconds=2.0)
    with TestClient(app) as client, ExitStack() as stack:
        first, second, third, outside = [join(client) for _ in range(4)]
        assert join(client, first[1]) == first
        with connection(client, "") as unauthenticated, pytest.raises(WebSocketDisconnect) as error:
            unauthenticated.receive_json()
        assert error.value.code == 4401
        with pytest.raises(WebSocketDisconnect):
            with connection(client, first[1], "http://another.example"):
                pytest.fail("A different browser origin was accepted")
        with connection(client, first[1]) as initial:
            snapshot(initial, "waiting", 0)
        outside_socket = stack.enter_context(connection(client, outside[1]))
        snapshot(outside_socket, "waiting", 0)
        for _, cookie in (second, third):
            socket = stack.enter_context(connection(client, cookie))
            snapshot(socket, "waiting", 0)
        old = stack.enter_context(connection(client, first[1]))
        snapshot(old, "discussion", 1)
        message(old, 1, "Visible only in this room")
        assert old.receive_json()["type"] == "message"
        new = stack.enter_context(connection(client, first[1]))
        restored = snapshot(new, "discussion", 1)
        assert restored["you"] == first[0]
        assert restored["messages"][0]["text"] == "Visible only in this room"
        with pytest.raises(WebSocketDisconnect) as replaced:
            old.receive_json()
        assert replaced.value.code == 4409
        message(new, 1, "Replacement still connected")
        assert new.receive_json()["type"] == "message"
        # A session-scoped error is next for this connection, with no chat from the other room.
        message(outside_socket, 1, "My room has not started")
        assert outside_socket.receive_json()["type"] == "error"

    with sqlite3.connect(database) as db:
        assignments = db.execute(
            "SELECT session_id, count(*) FROM participants WHERE credential_hash IS NOT NULL GROUP BY session_id ORDER BY 2"
        ).fetchall()
        assert [row[1] for row in assignments] == [1, 3]


def test_disconnected_participants_abstain_and_zero_votes_have_no_winner(tmp_path):
    app, database = app_for(
        tmp_path, discussion_duration_seconds=0.25, voting_duration_seconds=0.2,
        reveal_intermediate_results=True,
    )
    with TestClient(app) as client:
        participants = [join(client) for _ in LABELS]
        with ExitStack() as stack:
            sockets = [stack.enter_context(connection(client, cookie)) for _, cookie in participants]
            state = snapshot(sockets[0], "discussion", 1)
            assert state["preliminary"] is None
        # All sockets stay disconnected until the server completes the experiment.
        limit = time.monotonic() + 3
        with sqlite3.connect(database) as db:
            while db.execute("SELECT phase FROM experiment_sessions").fetchone()[0] != "completed":
                assert time.monotonic() < limit, "The session stopped when all peers left"
                time.sleep(0.04)
        with connection(client, participants[0][1]) as socket:
            finished = snapshot(socket, "completed", 2)
            assert finished["preliminary"]["abstentions"] == 3
            assert finished["result"] == {"winner": None, "totals": dict.fromkeys(LABELS, 0), "abstentions": 3}

    with sqlite3.connect(database) as db:
        assert db.execute("SELECT COUNT(*) FROM votes WHERE selected IS NULL").fetchone()[0] == 6

    with TestClient(app) as restarted, connection(restarted, participants[0][1]) as socket:
        assert snapshot(socket, "completed", 2)["result"] == finished["result"]
