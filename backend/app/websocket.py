import asyncio

from fastapi import WebSocket, WebSocketDisconnect
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import HTTPConnection

from .experiment import ActionError, Experiment, Peer, Room
from .schemas import command

COOKIE = "group_lab_participant"
FRAME_LIMIT = 8192


def verify_origin(connection: HTTPConnection) -> bool:
    origin = connection.headers.get("origin")
    if origin is None:
        return True
    scheme = {"ws": "http", "wss": "https"}.get(connection.url.scheme, connection.url.scheme)
    return origin == f"{scheme}://{connection.url.netloc}"


async def read_actions(socket: WebSocket, experiment: Experiment, room: Room, peer: Peer) -> None:
    while True:
        frame = await socket.receive()
        if frame["type"] == "websocket.disconnect":
            return
        raw = frame.get("text")
        try:
            if raw is None or len(raw) > FRAME_LIMIT:
                raise ValueError
            action = command.validate_json(raw)
            mutation = asyncio.create_task(experiment.act(room, peer, action))
            try:
                await asyncio.shield(mutation)
            except asyncio.CancelledError:
                # Finish the transaction and any phase change when transport closes.
                await asyncio.gather(mutation, return_exceptions=True)
                raise
        except (ValidationError, ValueError):
            peer.send({"type": "error", "message": "Send a valid message or choose an eligible player."})
        except ActionError as exc:
            peer.send({"type": "error", "message": str(exc)})
        except SQLAlchemyError:
            peer.send({"type": "error", "message": "The action could not be saved. Please try again."})


async def write_events(socket: WebSocket, peer: Peer) -> None:
    while True:
        event = await peer.outbox.get()
        if isinstance(event, int):
            await socket.close(event)
            return
        await socket.send_json(event)


async def events(websocket: WebSocket) -> None:
    if not verify_origin(websocket):
        await websocket.close(1008)
        return
    await websocket.accept()
    experiment: Experiment = websocket.app.state.experiment
    peer = None
    room = None
    tasks: set[asyncio.Task] = set()
    try:
        participant = await experiment.identify(websocket.cookies.get(COOKIE))
        if participant is None:
            await websocket.close(4401)
            return
        peer = Peer(participant.label)
        room = await experiment.attach(participant, peer)
        if room is None:
            await websocket.send_json(await peer.outbox.get())
            await websocket.close(1000)
            return
        tasks = {
            asyncio.create_task(read_actions(websocket, experiment, room, peer)),
            asyncio.create_task(write_events(websocket, peer)),
        }
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    except (WebSocketDisconnect, OSError):
        pass
    except ActionError:
        await websocket.close(4401)
    except SQLAlchemyError:
        await websocket.close(1011)
    finally:
        try:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
        finally:
            if room is not None and peer is not None:
                # The ASGI caller can cancel the handler while the room lock is held.
                await asyncio.shield(experiment.detach(room, peer))
