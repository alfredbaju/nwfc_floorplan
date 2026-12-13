"""Share codes: one short string that reproduces a layout.

A layout is fully determined by the request (floors, room counts, second entrance) and the seed, because
generation is deterministic for a given seed (docs/ARCHITECTURE.md, "Determinism"). A code packs those into text
that is easy to paste into a chat or a URL (``?code=...``):

    NWFC1-f2b3a3k1l1c0e0-945501-Q       exact room counts: 2 floors, 3 bedrooms, 3 bathrooms, 1 kitchen, ...
    NWFC1-rand-945501-K                  random mode: the request is drawn from the seed

Letters in the middle part: f floors, b bedrooms, a bathrooms, k kitchens, l living rooms, c balconies,
e second kitchen entrance (0 or 1). The last letter is a checksum so a mistyped code is caught instead of
silently producing a different plan.

No Streamlit here; ``decode`` validates against the same limits as the app and the API.
"""

import re
from dataclasses import dataclass, field
from typing import Dict

PREFIX = "NWFC1"
MAX_SEED = 2_147_483_647
_FIELDS = {"f": "floors", "b": "BED", "a": "BATH", "k": "KIT", "l": "LIV", "c": "BALC", "e": "second_entrance"}
_ORDER = "fbaklce"
# the supported range (kept equal to multi_floor.MAX_ROOM_COUNTS; checked by a test)
LIMITS = {"BED": 8, "BATH": 8, "KIT": 2, "BALC": 3, "LIV": 4}


@dataclass(frozen=True)
class ShareCode:
    mode: str                      # "exact" or "random"
    seed: int
    floors: int = 1
    counts: Dict[str, int] = field(default_factory=dict)
    second_entrance: bool = False


def _checksum(body: str) -> str:
    return chr(ord("A") + sum((i + 1) * ord(ch) for i, ch in enumerate(body)) % 26)


def encode(code: ShareCode) -> str:
    """The text form of ``code``."""
    if not 0 <= code.seed <= MAX_SEED:
        raise ValueError(f"seed must be 0 to {MAX_SEED}")
    if code.mode == "random":
        middle = "rand"
    elif code.mode == "exact":
        parts = {"f": code.floors, "b": code.counts.get("BED", 0), "a": code.counts.get("BATH", 0),
                 "k": code.counts.get("KIT", 0), "l": code.counts.get("LIV", 0),
                 "c": code.counts.get("BALC", 0), "e": int(bool(code.second_entrance))}
        middle = "".join(f"{k}{parts[k]}" for k in _ORDER)
    else:
        raise ValueError(f"unknown mode {code.mode!r}")
    body = f"{PREFIX}-{middle}-{code.seed}"
    return f"{body}-{_checksum(body)}"


def decode(text: str) -> ShareCode:
    """Parse and validate a share code; raises ValueError with a plain message if it is not a usable code."""
    raw = (text or "").strip().replace(" ", "")
    pieces = raw.split("-")
    if len(pieces) != 4 or pieces[0].upper() != PREFIX:
        raise ValueError("not a share code (expected something like NWFC1-f1b2a1k1l1c0e0-12345-X)")
    prefix, middle, seed_text, check = pieces
    middle = middle.lower()
    body = f"{PREFIX}-{middle}-{seed_text}"
    if check.upper() != _checksum(body):
        raise ValueError("the code's check letter does not match: it was probably mistyped")
    if not seed_text.isdigit() or int(seed_text) > MAX_SEED:
        raise ValueError("the seed in the code is not a valid number")
    seed = int(seed_text)
    if middle == "rand":
        return ShareCode(mode="random", seed=seed)
    found = re.findall(r"([a-z])(\d+)", middle)
    if "".join(f"{k}{v}" for k, v in found) != middle or [k for k, _ in found] != list(_ORDER):
        raise ValueError("the room part of the code is malformed")
    vals = {_FIELDS[k]: int(v) for k, v in found}
    floors = vals.pop("floors")
    second = vals.pop("second_entrance")
    if not 1 <= floors <= 3:
        raise ValueError("a code can describe 1 to 3 floors")
    if second not in (0, 1):
        raise ValueError("the second-entrance flag must be 0 or 1")
    for room, n in vals.items():
        if n > LIMITS[room]:
            raise ValueError(f"at most {LIMITS[room]} of {room} are supported, the code has {n}")
    if floors > 1 and vals["LIV"] != 1:
        raise ValueError("a multi-floor building has exactly one living room per floor")
    if floors == 1 and vals["BALC"]:
        raise ValueError("balconies only go on upper floors")
    if vals["BED"] and vals["BATH"] > 2 * vals["BED"]:
        raise ValueError("at most 2 bathrooms per bedroom are supported")
    if min(vals["BED"], vals["BATH"], vals["KIT"], vals["LIV"]) < 1:
        raise ValueError("every building needs at least one bedroom, one bathroom, one kitchen and one living room")
    return ShareCode(mode="exact", seed=seed, floors=floors, counts={k: v for k, v in vals.items() if v},
                     second_entrance=bool(second))
