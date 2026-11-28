"""
main.py — TYPING FIGHTER multiplayer backend (FastAPI).

Endpoints
---------
GET  /health
        -> {"status": "ok"}

POST /api/quickmatch
        Join (or create) a waiting 1v1 quickmatch room. Returns the room_id
        to connect to over ``/ws/{room_id}``. If no opponent joins within
        8 seconds of room creation, an AI bot is auto-spawned into the room.

WS   /ws/quickmatch?name=<str>&archetype=<str>
        Queue-based quickmatch: holds the socket open, pairs it with
        another waiting socket (or spawns a bot after 8s), then hands the
        connection straight into the matched room's lobby/match loop.

WS   /ws/{room_id}?name=<str>&team=<ALPHA|BRAVO>&mode=<1v1|2v2>&archetype=<str>
        Private lobby + match socket. First player to connect to a new
        room_id chooses its mode (default 1v1). Supports 1v1 (2 players)
        and 2v2 (4 players, 2 per team), ready toggles, and a wpm_handicap
        setting.

Client -> server WS messages (JSON):
    {"type": "ready", "ready": true}
    {"type": "set_team", "team": "ALPHA"}
    {"type": "set_handicap", "wpm_handicap": true}
    {"type": "submit_word", "lane": "ATK", "word": "strike"}

Server -> client WS messages (JSON):
    {"type": "lobby_update", ...}
    {"type": "match_start", ...}
    {"type": "state_update", ...}
    {"type": "word_result", ...}
    {"type": "anti_cheat_flag", ...}
    {"type": "match_over", ...}
    {"type": "error", "message": ...}
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
import uuid
from typing import Dict, Optional

from fastapi import FastAPI, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

import words as words_mod
from game_engine import (
    BOT_FALLBACK_SECONDS,
    Archetype,
    Player,
    Room,
    RoomMode,
    RoomStatus,
    TEAM_NAMES,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("typing_fighter.main")

app = FastAPI(title="Typing Fighter Backend")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# In-memory state
# ---------------------------------------------------------------------------
ROOMS: Dict[str, Room] = {}
ROOMS_LOCK = asyncio.Lock()

# Quickmatch queue: a room_id waiting for an opponent (REST flow).
_QUICKMATCH_WAITING_REST: Optional[str] = None

# Quickmatch queue: a live websocket waiting for a pairing (WS flow).
_QUICKMATCH_WAITING_WS: Optional[dict] = None  # {"room_id": str, "event": asyncio.Event}
_QUICKMATCH_WS_LOCK = asyncio.Lock()

BOT_NAMES = ["CPU-Byte", "CPU-Glitch", "CPU-Nova", "CPU-Echo", "CPU-Vex"]


def _new_room_id() -> str:
    return uuid.uuid4().hex[:8]


def _parse_archetype(raw: Optional[str]) -> Archetype:
    if not raw:
        return Archetype.BALANCED
    try:
        return Archetype(raw.upper())
    except ValueError:
        return Archetype.BALANCED


def _parse_mode(raw: Optional[str]) -> RoomMode:
    if raw == "2v2":
        return RoomMode.TWO_V_TWO
    return RoomMode.ONE_V_ONE


# ---------------------------------------------------------------------------
# Broadcast helpers
# ---------------------------------------------------------------------------
async def _safe_send(ws: WebSocket, payload: dict) -> None:
    try:
        await ws.send_json(payload)
    except Exception:
        # Socket likely already closed; disconnect handling elsewhere will
        # clean up membership.
        pass


async def broadcast(room: Room, payload: dict) -> None:
    for player in list(room.players.values()):
        if player.is_bot or player.websocket is None:
            continue
        await _safe_send(player.websocket, payload)


def lobby_payload(room: Room) -> dict:
    return {
        "type": "lobby_update",
        "room_id": room.id,
        "mode": room.mode.value,
        "wpm_handicap": room.wpm_handicap,
        "status": room.status.value,
        "capacity": room.capacity(),
        "teams": {name: team.to_public() for name, team in room.teams.items()},
    }


# ---------------------------------------------------------------------------
# Match lifecycle helpers
# ---------------------------------------------------------------------------
async def maybe_start_match(room: Room) -> None:
    if room.status != RoomStatus.LOBBY:
        return
    if not room.all_ready():
        return
    room.start_match()
    await broadcast(
        room,
        {
            "type": "match_start",
            "room_id": room.id,
            "mode": room.mode.value,
            "wpm_handicap": room.wpm_handicap,
            "duration_seconds": room.time_remaining,
            "teams": {name: team.to_public() for name, team in room.teams.items()},
        },
    )

    async def on_match_over(telemetry: dict) -> None:
        await broadcast(room, {"type": "match_over", "room_id": room.id, "telemetry": telemetry})
        bot_tasks = getattr(room, "_bot_tasks", None)
        if bot_tasks:
            for t in bot_tasks:
                t.cancel()

    room._tick_task = asyncio.create_task(room.run_tick_loop(lambda p: broadcast(room, p), on_match_over))

    # Spin up simulated typing for any bot players.
    room._bot_tasks = [
        asyncio.create_task(_bot_loop(room, p)) for p in room.players.values() if p.is_bot
    ]


async def _bot_loop(room: Room, bot: Player) -> None:
    """
    Simulated opponent: periodically "types" one of its own active words.
    Picks pseudo-randomly between lanes with a bias toward ATK, and waits
    a human-plausible amount of time scaled to word length (keeps it well
    under the anti-cheat sustained-WPM ceiling).
    """
    rng = random.Random()
    try:
        while room.status == RoomStatus.IN_PROGRESS:
            lane = rng.choices(list(words_mod.LANES), weights=[0.55, 0.25, 0.20])[0]
            word = bot.board.get(lane, "")
            # ~45-85 effective WPM typing speed simulation.
            bot_wpm = rng.uniform(45, 85)
            think_time = max(0.4, (len(word) / 5.0) / (bot_wpm / 60.0))
            await asyncio.sleep(think_time)
            if room.status != RoomStatus.IN_PROGRESS:
                break
            result = room.handle_submit_word(bot.id, lane, word)
            await broadcast(
                room,
                {
                    "type": "word_result",
                    "player_id": bot.id,
                    "ok": result.ok,
                    "lane": result.lane,
                    "damage": result.damage,
                    "shield_absorbed": result.shield_absorbed,
                    "reflected": result.reflected,
                    "reflect_damage": result.reflect_damage,
                    "shield_gained": result.shield_gained,
                    "overdrive_gain": result.overdrive_gain,
                    "finisher": result.finisher,
                    "combo": result.combo,
                    "new_word": result.new_word,
                },
            )
    except asyncio.CancelledError:
        pass
    except Exception:
        logger.exception("Bot loop crashed for bot %s in room %s", bot.id, room.id)


async def spawn_bot(room: Room) -> None:
    name = random.choice(BOT_NAMES)
    bot_team = None
    counts = room.team_counts()
    per_team_cap = room.capacity() // 2
    for name_t, count in counts.items():
        if count < per_team_cap:
            bot_team = name_t
            break
    bot = room.add_player(
        name=name,
        websocket=None,
        archetype=random.choice(list(Archetype)),
        team=bot_team,
        is_bot=True,
    )
    bot.ready = True
    await broadcast(room, lobby_payload(room))
    await maybe_start_match(room)


async def schedule_bot_fallback(room: Room) -> None:
    async def _waiter():
        await asyncio.sleep(BOT_FALLBACK_SECONDS)
        if room.status == RoomStatus.LOBBY and not room.is_full():
            await spawn_bot(room)

    room._bot_timeout_task = asyncio.create_task(_waiter())


async def cancel_bot_fallback(room: Room) -> None:
    if room._bot_timeout_task and not room._bot_timeout_task.done():
        room._bot_timeout_task.cancel()


# ---------------------------------------------------------------------------
# REST endpoints
# ---------------------------------------------------------------------------
@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/api/quickmatch")
async def api_quickmatch() -> dict:
    """
    REST quickmatch: pairs with a waiting room if one exists, else creates
    a new 1v1 room and schedules an 8s AI-bot fallback. The caller still
    connects to actual gameplay via ``/ws/{room_id}``.
    """
    global _QUICKMATCH_WAITING_REST
    async with ROOMS_LOCK:
        room_id = _QUICKMATCH_WAITING_REST
        if room_id and room_id in ROOMS and not ROOMS[room_id].is_full():
            room = ROOMS[room_id]
            _QUICKMATCH_WAITING_REST = None
            return {"room_id": room.id, "mode": room.mode.value, "paired": True}

        room = Room(_new_room_id(), RoomMode.ONE_V_ONE)
        room.is_quickmatch = True
        ROOMS[room.id] = room
        _QUICKMATCH_WAITING_REST = room.id
        await schedule_bot_fallback(room)
        return {"room_id": room.id, "mode": room.mode.value, "paired": False}


# ---------------------------------------------------------------------------
# WS: /ws/quickmatch — queue-based pairing over a live socket
# ---------------------------------------------------------------------------
@app.websocket("/ws/quickmatch")
async def ws_quickmatch(
    websocket: WebSocket,
    name: str = Query(default="Player"),
    archetype: str = Query(default="BALANCED"),
):
    global _QUICKMATCH_WAITING_WS
    await websocket.accept()
    arch = _parse_archetype(archetype)

    async with _QUICKMATCH_WS_LOCK:
        waiting = _QUICKMATCH_WAITING_WS
        if waiting is not None and waiting["room_id"] in ROOMS:
            room = ROOMS[waiting["room_id"]]
            _QUICKMATCH_WAITING_WS = None
            await cancel_bot_fallback(room)
        else:
            room = Room(_new_room_id(), RoomMode.ONE_V_ONE)
            room.is_quickmatch = True
            ROOMS[room.id] = room
            _QUICKMATCH_WAITING_WS = {"room_id": room.id}
            await schedule_bot_fallback(room)

    try:
        player = room.add_player(name=name, websocket=websocket, archetype=arch)
    except ValueError:
        await _safe_send(websocket, {"type": "error", "message": "room_full"})
        await websocket.close()
        return

    await _safe_send(
        websocket, {"type": "joined", "room_id": room.id, "player_id": player.id, "team": player.team}
    )
    await broadcast(room, lobby_payload(room))

    # Quickmatch auto-readies players — no manual ready toggle needed,
    # since there's no "lobby browsing" step.
    player.ready = True
    await broadcast(room, lobby_payload(room))
    if room.is_full():
        async with _QUICKMATCH_WS_LOCK:
            if _QUICKMATCH_WAITING_WS and _QUICKMATCH_WAITING_WS["room_id"] == room.id:
                _QUICKMATCH_WAITING_WS = None
        await cancel_bot_fallback(room)
        await maybe_start_match(room)

    await _room_socket_loop(room, player, websocket)


# ---------------------------------------------------------------------------
# WS: /ws/{room_id} — private lobby (1v1 / 2v2)
# ---------------------------------------------------------------------------
@app.websocket("/ws/{room_id}")
async def ws_room(
    websocket: WebSocket,
    room_id: str,
    name: str = Query(default="Player"),
    team: Optional[str] = Query(default=None),
    mode: Optional[str] = Query(default=None),
    archetype: str = Query(default="BALANCED"),
):
    await websocket.accept()
    arch = _parse_archetype(archetype)

    async with ROOMS_LOCK:
        room = ROOMS.get(room_id)
        if room is None:
            room = Room(room_id, _parse_mode(mode))
            ROOMS[room_id] = room

    if room.status != RoomStatus.LOBBY:
        await _safe_send(websocket, {"type": "error", "message": "match_already_in_progress"})
        await websocket.close()
        return

    requested_team = team.upper() if team and team.upper() in TEAM_NAMES else None
    try:
        player = room.add_player(
            name=name, websocket=websocket, archetype=arch, team=requested_team
        )
    except ValueError:
        await _safe_send(websocket, {"type": "error", "message": "room_full"})
        await websocket.close()
        return

    await _safe_send(
        websocket,
        {
            "type": "joined",
            "room_id": room.id,
            "player_id": player.id,
            "team": player.team,
            "mode": room.mode.value,
        },
    )
    await broadcast(room, lobby_payload(room))

    await _room_socket_loop(room, player, websocket)


# ---------------------------------------------------------------------------
# Shared per-connection receive loop (used by both WS endpoints)
# ---------------------------------------------------------------------------
async def _room_socket_loop(room: Room, player: Player, websocket: WebSocket) -> None:
    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")

            if msg_type == "ready":
                player.ready = bool(msg.get("ready", True))
                await broadcast(room, lobby_payload(room))
                await maybe_start_match(room)

            elif msg_type == "set_team" and room.status == RoomStatus.LOBBY:
                new_team = str(msg.get("team", "")).upper()
                if new_team in TEAM_NAMES:
                    per_cap = room.capacity() // 2
                    if room.team_counts()[new_team] < per_cap or new_team == player.team:
                        old_team = room.teams[player.team]
                        old_team.players = [p for p in old_team.players if p.id != player.id]
                        player.team = new_team
                        room.teams[new_team].players.append(player)
                        player.ready = False
                        await broadcast(room, lobby_payload(room))

            elif msg_type == "set_handicap" and room.status == RoomStatus.LOBBY:
                room.wpm_handicap = bool(msg.get("wpm_handicap", False))
                await broadcast(room, lobby_payload(room))

            elif msg_type == "submit_word":
                if room.status != RoomStatus.IN_PROGRESS:
                    await _safe_send(websocket, {"type": "error", "message": "match_not_active"})
                    continue
                lane = str(msg.get("lane", "")).upper()
                word = str(msg.get("word", ""))
                result = room.handle_submit_word(player.id, lane, word)
                payload = {
                    "type": "word_result",
                    "player_id": player.id,
                    "ok": result.ok,
                    "lane": result.lane,
                    "reason": result.reason,
                    "damage": result.damage,
                    "shield_absorbed": result.shield_absorbed,
                    "reflected": result.reflected,
                    "reflect_damage": result.reflect_damage,
                    "shield_gained": result.shield_gained,
                    "overdrive_gain": result.overdrive_gain,
                    "finisher": result.finisher,
                    "combo": result.combo,
                    "wpm": round(result.wpm, 1),
                    "new_word": result.new_word,
                }
                await broadcast(room, payload)
                if not result.ok and result.reason == "anti_cheat_sustained_wpm":
                    await _safe_send(
                        websocket,
                        {
                            "type": "anti_cheat_flag",
                            "reason": "sustained_wpm_exceeds_limit",
                            "wpm": round(result.wpm, 1),
                        },
                    )

            elif msg_type == "ping":
                await _safe_send(websocket, {"type": "pong", "t": time.time()})

            else:
                await _safe_send(websocket, {"type": "error", "message": f"unknown_message_type:{msg_type}"})

    except WebSocketDisconnect:
        pass
    except Exception:
        logger.exception("Connection loop crashed for player %s in room %s", player.id, room.id)
    finally:
        await _handle_disconnect(room, player)


async def _handle_disconnect(room: Room, player: Player) -> None:
    room.remove_player(player.id)
    if room.status == RoomStatus.IN_PROGRESS:
        # Forfeit: the disconnecting player's team immediately loses, unless
        # they have a living teammate still connected (2v2).
        team = room.teams[player.team]
        if not any(not p.is_bot and p.websocket is not None for p in team.players):
            team.hp = 0
            room.winner = room.other_team_name(player.team)
            if room.status == RoomStatus.IN_PROGRESS:
                room.status = RoomStatus.FINISHED
                await broadcast(
                    room,
                    {
                        "type": "match_over",
                        "room_id": room.id,
                        "telemetry": room.build_telemetry(),
                        "reason": "opponent_disconnected",
                    },
                )
                if room._tick_task:
                    room._tick_task.cancel()
    else:
        await broadcast(room, lobby_payload(room))

    if not room.players:
        global _QUICKMATCH_WAITING_REST, _QUICKMATCH_WAITING_WS
        ROOMS.pop(room.id, None)
        if _QUICKMATCH_WAITING_REST == room.id:
            _QUICKMATCH_WAITING_REST = None
        if _QUICKMATCH_WAITING_WS and _QUICKMATCH_WAITING_WS.get("room_id") == room.id:
            _QUICKMATCH_WAITING_WS = None


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
