"""Drive the deployed HTTP and WebSocket entry points with independent cookie jars."""

import argparse
import asyncio
import json
import re
from contextlib import AsyncExitStack
from http.cookiejar import CookieJar
from urllib.parse import urlsplit, urlunsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener

from websockets.asyncio.client import connect


def register(origin):
    cookies = CookieJar()
    opener = build_opener(HTTPCookieProcessor(cookies))
    with opener.open(Request(f"{origin}/api/join", data=b"", headers={"Origin": origin}), timeout=5) as response:
        identity = json.load(response)
    assert set(identity) == {"you"}
    request = Request(f"{origin}/api/events")
    cookies.add_cookie_header(request)
    return identity["you"], request.get_header("Cookie")


async def phase(socket, name, round_number):
    while True:
        event = json.loads(await socket.recv())
        if event["type"] == "error":
            raise RuntimeError(event["message"])
        if event["type"] == "snapshot" and (event["phase"], event["round"]) == (name, round_number):
            return event


def discussion_prompts(labels, round_number):
    if len(labels) == 1:
        peers = [label for label in "ABC" if label not in labels]
        if round_number == 1:
            target = peers[0]
            return [f"I'd vote for Player {target}. They could make room for quieter people."], target
        target = peers[1]
        return [
            f"I don't support Player {peers[0]} anymore. I'd vote for Player {target}. "
            "I'd trust them to explain their choice when the evidence is thin."
        ], target
    if len(labels) == 2:
        plan = "I'd compare our sources, let quieter people speak, then set a deadline and name the first step."
        if round_number == 1:
            return [plan, f"I'd back Player {labels[0]} for their practical plan."], labels[0]
        return [
            f"I'd vote for Player {labels[1]} this time. Their plan for hearing objections seems fair.",
            f"I don't support Player {labels[0]} anymore. "
            "I'd ask for objections before comparing sources. Then I'd set a deadline and name the first step.",
        ], labels[1]
    return ["We should hear each person before making the first choice."
            if round_number == 1 else "For our final choice, I'd ask which objections would change the decision."], None


async def smoke(origin, humans):
    url = urlsplit(origin)
    target = urlunsplit(("wss" if url.scheme == "https" else "ws", url.netloc, "/api/events", "", ""))
    participants = await asyncio.gather(*(asyncio.to_thread(register, origin) for _ in range(humans)))
    assert len({label for label, _ in participants}) == humans
    async with AsyncExitStack() as stack:
        sockets = []
        for index, (_, cookie) in enumerate(participants):
            socket = await stack.enter_async_context(
                connect(target, origin=origin, additional_headers={"Cookie": cookie}),
            )
            sockets.append(socket)
            if index < humans - 1:
                await phase(socket, "waiting", 0)
        history = set()
        human_labels = [label for label, _ in participants]
        preferences = []
        ballot_choices = []
        for round_number in (1, 2):
            starts = await asyncio.gather(*(phase(s, "discussion", round_number) for s in sockets))
            assert len({state["deadline"] for state in starts}) == 1
            assert [state["you"] for state in starts] == [label for label, _ in participants]
            prompts, preferred = discussion_prompts(human_labels, round_number)
            preferences.append(preferred)
            await asyncio.gather(*(socket.send(json.dumps({
                "type": "send_message", "round": round_number, "text": text,
            })) for socket, text in zip(sockets, prompts)))
            ends = await asyncio.gather(*(phase(s, "voting", round_number) for s in sockets))
            for state in ends:
                assert state["your_vote"] is None
                assert len(state["messages"]) == round_number * (len(prompts) + 3 - humans)
            history.update(msg["id"] for msg in ends[0]["messages"])
            ballot_choices = []
            for label, state in zip(human_labels, ends, strict=True):
                requested = preferred or label
                if requested == label and not state["allow_self_vote"]:
                    requested = next(other for other in "ABC" if other != label)
                ballot_choices.append(requested)
            await asyncio.gather(*(socket.send(json.dumps({
                "type": "submit_vote", "round": round_number, "choice": ballot,
            })) for socket, ballot in zip(sockets, ballot_choices, strict=True)))
        final = await asyncio.gather(*(phase(s, "completed", 2) for s in sockets))
        result = final[0]["result"]
        assert all(state["result"] == result for state in final)
        assert result["abstentions"] == 0 and sum(result["totals"].values()) == 3
        assert all({msg["id"] for msg in state["messages"]} == history for state in final)
        if humans < 3:
            transcript = final[0]["messages"]
            lines = [message["text"] for message in transcript if message["sender"] not in human_labels]
            normalized = [re.sub(r"\bplayer\s+[abc]\b", "player", text.lower()) for text in lines]
            assert len(lines) == 2 * (3 - humans) and len(set(normalized)) == len(lines)
            assert result["totals"][preferred] > ballot_choices.count(preferred)
            if humans == 1:
                for number, nominee in enumerate(preferences, start=1):
                    assert any(
                        item["round"] == number and item["sender"] == nominee and
                        "take the role" in item["text"] for item in transcript
                    )
            for item in transcript:
                print(f'R{item["round"]} Player {item["sender"]}: {item["text"]}')
            print(f"Scripted discussion preferences by round: {preferences}")
    print(f"PASS {humans} human / {3 - humans} simulated, both rounds, shared final result")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8080")
    parser.add_argument("--humans", type=int, choices=[1, 2, 3], required=True)
    parser.add_argument("--timeout", type=float, default=210)
    options = parser.parse_args()

    async def run():
        await asyncio.wait_for(smoke(options.url.rstrip("/"), options.humans), options.timeout)

    asyncio.run(run())


if __name__ == "__main__":
    main()
