"""Drive the deployed HTTP and WebSocket entry points with independent cookie jars."""

import argparse
import asyncio
import json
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
        for round_number in (1, 2):
            starts = await asyncio.gather(*(phase(s, "discussion", round_number) for s in sockets))
            assert len({state["deadline"] for state in starts}) == 1
            assert [state["you"] for state in starts] == [label for label, _ in participants]
            await sockets[0].send(json.dumps({
                "type": "send_message", "round": round_number,
                "text": "Evidence and fairness would help the group make a decision.",
            }))
            ends = await asyncio.gather(*(phase(s, "voting", round_number) for s in sockets))
            for state in ends:
                assert state["your_vote"] is None
                assert len(state["messages"]) == round_number * (4 - humans)
            history.update(msg["id"] for msg in ends[0]["messages"])
            await asyncio.gather(*(socket.send(json.dumps({
                "type": "submit_vote", "round": round_number,
                "choice": label if state["allow_self_vote"] else next(other for other in "ABC" if other != label),
            })) for socket, (label, _), state in zip(sockets, participants, ends, strict=True)))
        final = await asyncio.gather(*(phase(s, "completed", 2) for s in sockets))
        result = final[0]["result"]
        assert all(state["result"] == result for state in final)
        assert result["abstentions"] == 0 and sum(result["totals"].values()) == 3
        assert all({msg["id"] for msg in state["messages"]} == history for state in final)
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
