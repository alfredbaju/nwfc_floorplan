"""Share codes: round trip, validation, limits, and that a code really reproduces a layout."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from multi_floor import MAX_ROOM_COUNTS, generate_multi_floor_building
from sharecode import LIMITS, ShareCode, decode, encode
from tileset import Tileset

TILESET = os.path.join(os.path.dirname(__file__), "..", "data", "tileset_core.json")


def _exact(**kw):
    base = dict(mode="exact", seed=945501, floors=2, counts={"BED": 3, "BATH": 3, "KIT": 1, "LIV": 1, "BALC": 0})
    base.update(kw)
    return ShareCode(**base)


def test_exact_code_round_trips_and_has_the_documented_shape():
    code = _exact(counts={"BED": 3, "BATH": 3, "KIT": 1, "LIV": 1, "BALC": 1}, second_entrance=True)
    text = encode(code)
    assert text.startswith("NWFC1-f2b3a3k1l1c1e1-945501-")
    back = decode(text)
    assert (back.mode, back.seed, back.floors, back.second_entrance) == ("exact", 945501, 2, True)
    assert back.counts == {"BED": 3, "BATH": 3, "KIT": 1, "LIV": 1, "BALC": 1}


def test_random_code_round_trips():
    text = encode(ShareCode(mode="random", seed=7))
    assert text.startswith("NWFC1-rand-7-")
    back = decode(text)
    assert back.mode == "random" and back.seed == 7


def test_decode_ignores_case_and_spaces():
    text = encode(_exact())
    assert decode(" " + text.lower() + " ").seed == 945501
    assert decode(text[:12] + " " + text[12:]).floors == 2


def test_a_mistyped_code_is_caught_by_the_check_letter():
    text = encode(_exact())
    for i, ch in enumerate(text):
        if ch.isdigit() and i > 6:
            bad = text[:i] + str((int(ch) + 1) % 10) + text[i + 1:]
            with pytest.raises(ValueError):
                decode(bad)
            break


@pytest.mark.parametrize("junk", ["", "hello", "NWFC1", "NWFC2-rand-1-A", "NWFC1-rand-x-A", None])
def test_junk_is_refused_with_a_message(junk):
    with pytest.raises(ValueError):
        decode(junk)


def _forge(middle, seed="1"):
    """A code with a correct check letter but a request that should still be refused."""
    from sharecode import _checksum
    body = f"NWFC1-{middle}-{seed}"
    return f"{body}-{_checksum(body)}"


@pytest.mark.parametrize("middle", [
    "f4b1a1k1l1c0e0",    # four floors
    "f1b9a1k1l1c0e0",    # too many bedrooms
    "f1b2a1k3l1c0e0",    # too many kitchens
    "f2b2a2k1l2c0e0",    # two living rooms per floor
    "f1b2a2k1l1c1e0",    # balcony on one floor
    "f1b1a3k1l1c0e0",    # more than 2 bathrooms per bedroom
    "f1b0a0k0l0c0e0",    # no rooms
    "f1b0a1k1l1c0e0",    # no bedroom
    "f1b1a0k1l1c0e0",    # no bathroom
    "f1b1a1k0l1c0e0",    # no kitchen
    "f1b1a1k1l5c0e0",    # five living rooms
    "f1b1a1k1l1c0e2",    # bad flag
    "f1b1a1k1l1c0",      # a field missing
    "b1f1a1k1l1c0e0",    # wrong order
])
def test_requests_the_app_would_refuse_are_refused(middle):
    with pytest.raises(ValueError):
        decode(_forge(middle))


def test_seed_must_fit():
    with pytest.raises(ValueError):
        decode(_forge("rand", "99999999999"))
    with pytest.raises(ValueError):
        encode(ShareCode(mode="random", seed=-1))


def test_limits_match_the_generators_limits():
    assert {k: v for k, v in LIMITS.items() if k != "LIV"} == MAX_ROOM_COUNTS


def test_a_code_reproduces_the_same_building():
    """The point of a code: the same request and seed give the same tile grids."""
    ts = Tileset.load(TILESET)
    code = decode(encode(_exact(counts={"BED": 2, "BATH": 2, "KIT": 1, "LIV": 1})))
    grids = []
    for _ in range(2):
        floors = generate_multi_floor_building(ts, num_floors=code.floors, room_counts=dict(code.counts), C=4,
                                               enforce_layer2=True, context_scorer=None, seed=code.seed,
                                               second_entrance_near_kitchen=code.second_entrance)
        grids.append([f.grid for f in floors])
    assert grids[0] == grids[1]
