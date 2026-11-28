"""
game_engine.py — Authoritative combat engine for TYPING FIGHTER.

Nothing in this module trusts the client beyond the literal characters it
typed. All damage, shield, overdrive, timing and win-condition logic is
computed here so a modified client cannot deal illegitimate damage or
fake a win.

Design notes on team-pool model
--------------------------------
1v1 and 2v2 share one model: every match has exactly two Teams, ALPHA and
BRAVO. Each Team owns a *shared* HP/Shield pool sized at
``1000 * len(players)``. In 1v1 each team simply has one player, so this
degenerates to the simple "1000 HP each" case described in the spec.
Overdrive and word boards remain per-player (each player types their own
words); ATK/ULT-finisher damage is dealt to the enemy team's shared pool,
and DEF shields/reflects apply to the caster's own team pool. This keeps
2v2 strategically coherent (teammates can shield for each other) without
a special-cased ruleset.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Deque, Dict, List, Optional

import words as words_mod

logger = logging.getLogger("typing_fighter.engine")

# ---------------------------------------------------------------------------
# Tunables
# ---------------------------------------------------------------------------
STARTING_HP = 1000
MATCH_DURATION_SECONDS = 99
DEF_SHIELD_GAIN = 60
REFLECT_WINDOW_SECONDS = 1.5
REFLECT_FRACTION = 0.5
OVERDRIVE_MAX = 100
OVERDRIVE_GAIN_BASE = 35
NETRUNNER_OVERDRIVE_MULT = 1.30
OVERDRIVE_FINISHER_DAMAGE = 150
HEAVY_WORD_LEN_THRESHOLD = 8
HEAVY_DAMAGE_MULT = 1.25
STRIKER_COMBO_MULT = 1.15
COMBO_STEP = 0.10
COMBO_MULT_CAP = 3.0
MAX_SUSTAINED_WPM = 240.0
WPM_SAMPLE_WINDOW = 5          # rolling window for sustained-WPM check
WPM_MIN_SAMPLES = 3            # don't flag until we have enough samples
MIN_WORD_TIME_SECONDS = 0.05   # floor to avoid div-by-zero / instant-paste spikes
BOT_FALLBACK_SECONDS = 8
HANDICAP_DAMAGE_MULT = 0.85    # applied to the higher-WPM side when wpm_handicap is on

TEAM_NAMES = ("ALPHA", "BRAVO")


class Archetype(str, Enum):
    STRIKER = "STRIKER"
    HEAVY = "HEAVY"
    NETRUNNER = "NETRUNNER"
    BALANCED = "BALANCED"


class RoomStatus(str, Enum):
    LOBBY = "LOBBY"
    IN_PROGRESS = "IN_PROGRESS"
    FINISHED = "FINISHED"


class RoomMode(str, Enum):
    ONE_V_ONE = "1v1"
    TWO_V_TWO = "2v2"


MODE_CAPACITY = {RoomMode.ONE_V_ONE: 2, RoomMode.TWO_V_TWO: 4}


# ---------------------------------------------------------------------------
# Data models
# ---------------------------------------------------------------------------
@dataclass
class WordSubmissionResult:
    ok: bool
    lane: Optional[str] = None
    reason: Optional[str] = None          # populated when ok is False
    damage: int = 0
    shield_absorbed: int = 0
    reflected: bool = False
    reflect_damage: int = 0
    shield_gained: int = 0
    overdrive_gain: int = 0
    finisher: bool = False
    new_word: Optional[str] = None
    combo: int = 0
    wpm: float = 0.0
    handicapped: bool = False


@dataclass
class Player:
    id: str
    name: str
    team: str
    websocket: Any = None
    archetype: Archetype = Archetype.BALANCED
    is_bot: bool = False
    ready: bool = False

    hp_share: int = STARTING_HP   # informational per-player HP contribution
    overdrive: int = 0
    combo: int = 0

    board: Dict[str, str] = field(default_factory=dict)
    word_assigned_time: Dict[str, float] = field(default_factory=dict)
    recent_wpm: Deque[float] = field(default_factory=lambda: deque(maxlen=WPM_SAMPLE_WINDOW))

    words_typed: int = 0
    damage_dealt: int = 0
    damage_taken: int = 0
    shield_granted: int = 0
    finishers_used: int = 0
    cheat_flags: int = 0

    def to_public(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "team": self.team,
            "archetype": self.archetype.value,
            "is_bot": self.is_bot,
            "ready": self.ready,
            "overdrive": self.overdrive,
            "combo": self.combo,
            "board": dict(self.board),
        }

    def telemetry(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "team": self.team,
            "archetype": self.archetype.value,
            "words_typed": self.words_typed,
            "damage_dealt": self.damage_dealt,
            "damage_taken": self.damage_taken,
            "shield_granted": self.shield_granted,
            "finishers_used": self.finishers_used,
            "cheat_flags": self.cheat_flags,
            "final_combo": self.combo,
        }


@dataclass
class Team:
    name: str
    players: List[Player] = field(default_factory=list)
    hp: int = 0
    max_hp: int = 0
    shield: int = 0
    # Most recent hit this team's pool took, for DEF-reflect timing.
    last_hit: Optional[dict] = None  # {damage, time, attacker_id, attacker_team}

    def alive(self) -> bool:
        return self.hp > 0

    def to_public(self) -> dict:
        return {
            "name": self.name,
            "hp": self.hp,
            "max_hp": self.max_hp,
            "shield": self.shield,
            "players": [p.to_public() for p in self.players],
        }


def _combo_multiplier(player: Player) -> float:
    step = COMBO_STEP * (STRIKER_COMBO_MULT if player.archetype == Archetype.STRIKER else 1.0)
    mult = 1.0 + player.combo * step
    return min(mult, COMBO_MULT_CAP)


class Room:
    """One match instance: lobby state, teams, and the authoritative tick loop."""

    def __init__(self, room_id: str, mode: RoomMode, wpm_handicap: bool = False):
        self.id = room_id
        self.mode = mode
        self.wpm_handicap = wpm_handicap
        self.status = RoomStatus.LOBBY
        self.teams: Dict[str, Team] = {
            "ALPHA": Team(name="ALPHA"),
            "BRAVO": Team(name="BRAVO"),
        }
        self.players: Dict[str, Player] = {}
        self.time_remaining: int = MATCH_DURATION_SECONDS
        self.started_at: Optional[float] = None
        self._tick_task: Optional[asyncio.Task] = None
        self._bot_timeout_task: Optional[asyncio.Task] = None
        self._bot_tasks: list = []
        self._lock = asyncio.Lock()
        self.winner: Optional[str] = None
        self.is_quickmatch: bool = False
        self.rng = random.Random()

    # -- lobby / membership -------------------------------------------------
    def capacity(self) -> int:
        return MODE_CAPACITY[self.mode]

    def is_full(self) -> bool:
        return len(self.players) >= self.capacity()

    def team_counts(self) -> Dict[str, int]:
        return {name: len(team.players) for name, team in self.teams.items()}

    def assign_team(self, preferred: Optional[str] = None) -> str:
        counts = self.team_counts()
        per_team_cap = self.capacity() // 2
        if preferred in TEAM_NAMES and counts[preferred] < per_team_cap:
            return preferred
        # Balance: put the player on whichever team has fewer members.
        return min(counts, key=lambda k: counts[k])

    def add_player(
        self,
        name: str,
        websocket: Any,
        archetype: Archetype = Archetype.BALANCED,
        team: Optional[str] = None,
        is_bot: bool = False,
    ) -> Player:
        if self.is_full():
            raise ValueError("room_full")
        assigned_team = self.assign_team(team)
        player = Player(
            id=str(uuid.uuid4())[:8],
            name=name,
            team=assigned_team,
            websocket=websocket,
            archetype=archetype,
            is_bot=is_bot,
            board=words_mod.generate_board(self.rng),
        )
        now = time.time()
        for lane in words_mod.LANES:
            player.word_assigned_time[lane] = now
        self.players[player.id] = player
        self.teams[assigned_team].players.append(player)
        return player

    def remove_player(self, player_id: str) -> Optional[Player]:
        player = self.players.pop(player_id, None)
        if player:
            team = self.teams[player.team]
            team.players = [p for p in team.players if p.id != player.id]
        return player

    def other_team_name(self, team_name: str) -> str:
        return "BRAVO" if team_name == "ALPHA" else "ALPHA"

    def all_ready(self) -> bool:
        return self.is_full() and all(p.ready for p in self.players.values())

    # -- match lifecycle ------------------------------------------------------
    def start_match(self) -> None:
        if self.status != RoomStatus.LOBBY:
            return
        self.status = RoomStatus.IN_PROGRESS
        self.started_at = time.time()
        self.time_remaining = MATCH_DURATION_SECONDS
        now = time.time()
        for team in self.teams.values():
            team.max_hp = STARTING_HP * max(len(team.players), 1)
            team.hp = team.max_hp
            team.shield = 0
            team.last_hit = None
        for player in self.players.values():
            player.overdrive = 0
            player.combo = 0
            player.board = words_mod.generate_board(self.rng)
            for lane in words_mod.LANES:
                player.word_assigned_time[lane] = now

    def build_state_payload(self) -> dict:
        return {
            "type": "state_update",
            "room_id": self.id,
            "status": self.status.value,
            "time_remaining": self.time_remaining,
            "wpm_handicap": self.wpm_handicap,
            "teams": {name: team.to_public() for name, team in self.teams.items()},
        }

    def build_telemetry(self) -> dict:
        return {
            "duration_seconds": MATCH_DURATION_SECONDS - self.time_remaining,
            "winner": self.winner,
            "teams": {
                name: {
                    "final_hp": team.hp,
                    "final_shield": team.shield,
                    "players": [p.telemetry() for p in team.players],
                }
                for name, team in self.teams.items()
            },
        }

    def check_victory(self) -> Optional[str]:
        alpha_alive = self.teams["ALPHA"].alive()
        bravo_alive = self.teams["BRAVO"].alive()
        if alpha_alive and bravo_alive:
            return None
        if not alpha_alive and not bravo_alive:
            return "DRAW"
        return "ALPHA" if alpha_alive else "BRAVO"

    def check_time_expired_winner(self) -> str:
        a, b = self.teams["ALPHA"], self.teams["BRAVO"]
        if a.hp == b.hp:
            return "DRAW"
        return "ALPHA" if a.hp > b.hp else "BRAVO"

    # -- anti-cheat -------------------------------------------------------
    def _validate_submission(
        self, player: Player, lane: str, raw_word: str, now: float
    ) -> tuple[bool, str, float]:
        if lane not in words_mod.LANES:
            return False, "bad_lane", 0.0
        board_word = player.board.get(lane)
        if not board_word:
            return False, "no_active_word", 0.0
        if raw_word.strip().lower() != board_word.lower():
            return False, "mismatch", 0.0

        assigned_time = player.word_assigned_time.get(lane, now)
        elapsed = max(now - assigned_time, MIN_WORD_TIME_SECONDS)
        # WPM using the standard "5 chars = 1 word" convention.
        wpm = (len(board_word) / 5.0) / (elapsed / 60.0)

        player.recent_wpm.append(wpm)
        if len(player.recent_wpm) >= WPM_MIN_SAMPLES:
            avg_wpm = sum(player.recent_wpm) / len(player.recent_wpm)
            if avg_wpm > MAX_SUSTAINED_WPM:
                return False, "anti_cheat_sustained_wpm", wpm
        return True, "", wpm

    # -- lane resolution ----------------------------------------------------
    def _resolve_atk(
        self, player: Player, word: str, enemy_team: Team, now: float, handicap_mult: float
    ) -> WordSubmissionResult:
        combo_mult = _combo_multiplier(player)
        base = len(word) * 5 * combo_mult
        if player.archetype == Archetype.HEAVY and len(word) >= HEAVY_WORD_LEN_THRESHOLD:
            base *= HEAVY_DAMAGE_MULT
        base *= handicap_mult
        dmg = round(base)

        shield_absorbed = min(enemy_team.shield, dmg)
        enemy_team.shield -= shield_absorbed
        dmg_to_hp = dmg - shield_absorbed
        enemy_team.hp = max(0, enemy_team.hp - dmg_to_hp)

        enemy_team.last_hit = {
            "damage": dmg_to_hp,
            "time": now,
            "attacker_id": player.id,
            "attacker_team": player.team,
        }
        player.damage_dealt += dmg
        for p in enemy_team.players:
            p.damage_taken += dmg_to_hp // max(len(enemy_team.players), 1)

        return WordSubmissionResult(
            ok=True, lane="ATK", damage=dmg, shield_absorbed=shield_absorbed,
            handicapped=handicap_mult != 1.0,
        )

    def _resolve_def(self, player: Player, own_team: Team, now: float) -> WordSubmissionResult:
        last_hit = own_team.last_hit
        if (
            last_hit
            and last_hit["damage"] > 0
            and (now - last_hit["time"]) <= REFLECT_WINDOW_SECONDS
        ):
            reflect_dmg = round(last_hit["damage"] * REFLECT_FRACTION)
            attacker_team_name = last_hit["attacker_team"]
            attacker_team = self.teams[attacker_team_name]
            attacker_shield_absorbed = min(attacker_team.shield, reflect_dmg)
            attacker_team.shield -= attacker_shield_absorbed
            attacker_team.hp = max(0, attacker_team.hp - (reflect_dmg - attacker_shield_absorbed))
            own_team.last_hit = None  # consumed
            return WordSubmissionResult(
                ok=True, lane="DEF", reflected=True, reflect_damage=reflect_dmg
            )

        own_team.shield += DEF_SHIELD_GAIN
        player.shield_granted += DEF_SHIELD_GAIN
        return WordSubmissionResult(ok=True, lane="DEF", shield_gained=DEF_SHIELD_GAIN)

    def _resolve_ult(self, player: Player, word: str, enemy_team: Team) -> WordSubmissionResult:
        if player.overdrive >= OVERDRIVE_MAX:
            enemy_team.hp = max(0, enemy_team.hp - OVERDRIVE_FINISHER_DAMAGE)  # unblockable
            player.overdrive = 0
            player.finishers_used += 1
            player.damage_dealt += OVERDRIVE_FINISHER_DAMAGE
            return WordSubmissionResult(
                ok=True, lane="ULT", finisher=True, damage=OVERDRIVE_FINISHER_DAMAGE
            )

        gain = OVERDRIVE_GAIN_BASE
        if player.archetype == Archetype.NETRUNNER and words_mod.is_charged(word):
            gain = round(gain * NETRUNNER_OVERDRIVE_MULT)
        player.overdrive = min(OVERDRIVE_MAX, player.overdrive + gain)
        return WordSubmissionResult(ok=True, lane="ULT", overdrive_gain=gain)

    def handle_submit_word(self, player_id: str, lane: str, raw_word: str) -> WordSubmissionResult:
        now = time.time()
        player = self.players.get(player_id)
        if player is None:
            return WordSubmissionResult(ok=False, reason="unknown_player")
        if self.status != RoomStatus.IN_PROGRESS:
            return WordSubmissionResult(ok=False, reason="match_not_active")

        valid, reason, wpm = self._validate_submission(player, lane, raw_word, now)
        if not valid:
            player.combo = 0
            if reason == "anti_cheat_sustained_wpm":
                player.cheat_flags += 1
            return WordSubmissionResult(ok=False, reason=reason, lane=lane, wpm=wpm)

        player.words_typed += 1
        player.combo += 1

        own_team = self.teams[player.team]
        enemy_team = self.teams[self.other_team_name(player.team)]

        handicap_mult = 1.0
        if self.wpm_handicap and lane == "ATK":
            handicap_mult = self._handicap_multiplier_for(player, enemy_team)

        word = player.board[lane]
        if lane == "ATK":
            result = self._resolve_atk(player, word, enemy_team, now, handicap_mult)
        elif lane == "DEF":
            result = self._resolve_def(player, own_team, now)
        else:  # ULT
            result = self._resolve_ult(player, word, enemy_team)

        result.combo = player.combo
        result.wpm = wpm
        new_word = words_mod.replace_lane_word(player.board, lane, self.rng)
        player.word_assigned_time[lane] = now
        result.new_word = new_word
        return result

    def _handicap_multiplier_for(self, player: Player, enemy_team: Team) -> float:
        """
        wpm_handicap softens damage for whichever side is currently typing
        faster (rolling average), so a much faster typist doesn't steamroll
        a slower one. Only affects the attacking roll itself.
        """
        if not player.recent_wpm:
            return 1.0
        own_avg = sum(player.recent_wpm) / len(player.recent_wpm)
        enemy_avgs = [
            sum(p.recent_wpm) / len(p.recent_wpm) for p in enemy_team.players if p.recent_wpm
        ]
        if not enemy_avgs:
            return 1.0
        enemy_avg = sum(enemy_avgs) / len(enemy_avgs)
        return HANDICAP_DAMAGE_MULT if own_avg > enemy_avg * 1.15 else 1.0

    # -- tick loop ------------------------------------------------------------
    async def run_tick_loop(self, broadcast_fn, on_match_over) -> None:
        """
        Background task: ticks every second, broadcasts state_update, and
        ends the match on HP-zero or time-expired.
        """
        try:
            while self.status == RoomStatus.IN_PROGRESS:
                await asyncio.sleep(1)
                if self.status != RoomStatus.IN_PROGRESS:
                    break
                self.time_remaining = max(0, self.time_remaining - 1)

                victory = self.check_victory()
                if victory is not None:
                    self.winner = victory
                elif self.time_remaining <= 0:
                    self.winner = self.check_time_expired_winner()

                await broadcast_fn(self.build_state_payload())

                if self.winner is not None:
                    self.status = RoomStatus.FINISHED
                    await on_match_over(self.build_telemetry())
                    break
        except asyncio.CancelledError:
            raise
        except Exception:  # pragma: no cover - defensive, keep room alive
            logger.exception("Room %s tick loop crashed", self.id)
