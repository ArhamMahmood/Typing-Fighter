"""
words.py — Word banks and board generation for TYPING FIGHTER.

Each player has an active "board" of three words, one per lane:
    ATK  — attack lane, damage scales with word length
    DEF  — defense lane, grants shield or reflects damage
    ULT  — ultimate lane, builds Overdrive meter / triggers finisher

Rules enforced here:
    * Words within a single player's board always start with distinct
      letters, so auto-lock (the client matching keystrokes to a lane by
      first letter) never collides.
    * A pool of "charged" words (containing digits/symbols) exists so
      NETRUNNER's overdrive bonus has real targets to hit.
"""

from __future__ import annotations

import random
import re
from typing import Dict, Iterable, List, Optional

LANES: tuple[str, str, str] = ("ATK", "DEF", "ULT")

# ---------------------------------------------------------------------------
# Word banks
# ---------------------------------------------------------------------------
# Plain word pool — used for all lanes under normal circumstances.
_PLAIN_WORDS: List[str] = [
    "jab", "hit", "cut", "ram", "zap", "dash", "slam", "burn", "break",
    "crush", "pierce", "strike", "assault", "trample", "demolish",
    "obliterate", "annihilate", "devastate", "eviscerate", "incinerate",
    "block", "guard", "brace", "shield", "parry", "deflect", "fortify",
    "barrier", "bulwark", "stonewall", "ironclad", "impenetrable",
    "surge", "charge", "pulse", "spike", "boost", "rally", "ignite",
    "overclock", "catalyst", "momentum", "velocity", "amplitude",
    "vortex", "nebula", "quantum", "fracture", "cascade", "fulcrum",
    "render", "cipher", "vector", "matrix", "kernel", "protocol",
    "fathom", "echo", "glacier", "ember", "tundra", "cinder", "zephyr",
    "quartz", "basalt", "cobalt", "tectonic", "seismic", "granite",
    "falcon", "viper", "phoenix", "wraith", "specter", "sentinel",
    "titan", "colossus", "juggernaut", "behemoth", "leviathan",
    "flux", "static", "voltage", "circuit", "turbine", "reactor",
    "comet", "meteor", "eclipse", "aurora", "nova", "supernova",
]

# "Charged" words — contain a digit and/or symbol. These are the words
# NETRUNNER players want to see in the ULT lane for the overdrive bonus.
_CHARGED_WORDS: List[str] = [
    "d3fend", "ov3rclock!", "fire_wall", "encrypt10n", "root-kit",
    "pr0xy", "byp4ss", "exec$ute", "null_ptr", "h4ck3r", "l0gic_bomb",
    "fail2ban", "crypt0", "zer0-day", "n0de_9", "sh3ll", "p4tch_v2",
    "re-boot", "mem0ry_leak", "sudo!", "d3crypt", "fire_wire",
    "k3rnel_panic", "w0rm.exe", "tr0jan", "c4che_miss", "byte$ize",
]

ALL_WORDS: List[str] = _PLAIN_WORDS + _CHARGED_WORDS

_CHARGED_RE = re.compile(r"[0-9]|[^a-zA-Z0-9\s]")


def is_charged(word: str) -> bool:
    """True if the word contains a digit or symbol (NETRUNNER synergy)."""
    return bool(_CHARGED_RE.search(word))


def _first_letter(word: str) -> str:
    return word[0].lower()


def _pick_word(rng: random.Random, pool: Iterable[str]) -> str:
    return rng.choice(list(pool))


def generate_board(rng: Optional[random.Random] = None) -> Dict[str, str]:
    """
    Produce a fresh {lane: word} board where all three starting letters
    are distinct from one another. Retries with resampling until a valid
    combination is found (word bank is large/varied enough that this
    converges essentially immediately).
    """
    rng = rng or random
    for _ in range(200):
        candidate = {lane: _pick_word(rng, ALL_WORDS) for lane in LANES}
        letters = {_first_letter(w) for w in candidate.values()}
        if len(letters) == len(LANES):
            return candidate
    # Extremely unlikely fallback: force distinctness manually.
    used_letters: set[str] = set()
    board: Dict[str, str] = {}
    for lane in LANES:
        choice = _pick_word(rng, ALL_WORDS)
        tries = 0
        while _first_letter(choice) in used_letters and tries < 500:
            choice = _pick_word(rng, ALL_WORDS)
            tries += 1
        used_letters.add(_first_letter(choice))
        board[lane] = choice
    return board


def replace_lane_word(
    board: Dict[str, str], lane: str, rng: Optional[random.Random] = None
) -> str:
    """
    Replace the word at `lane` with a new one, keeping all starting
    letters on the board distinct. Returns the new word.
    """
    rng = rng or random
    other_letters = {
        _first_letter(w) for l, w in board.items() if l != lane and w
    }
    for _ in range(200):
        candidate = _pick_word(rng, ALL_WORDS)
        if _first_letter(candidate) not in other_letters:
            board[lane] = candidate
            return candidate
    # Fallback: accept a collision rather than loop forever (should not
    # realistically happen given pool size vs. 26 letters / 2 other lanes).
    candidate = _pick_word(rng, ALL_WORDS)
    board[lane] = candidate
    return candidate
