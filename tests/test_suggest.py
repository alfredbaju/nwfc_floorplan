"""Nearest-supported-request hints for refused room mixes."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from suggest import alternatives, refusal_reason

UNSUPPORTED = os.path.join(os.path.dirname(__file__), "..", "data", "unsupported_requests.json")


def _mix(floors, bed, bath, kit, balc, liv=1):
    counts = {"BED": bed, "BATH": bath, "KIT": kit, "LIV": liv}
    if balc:
        counts["BALC"] = balc
    return floors, counts


def test_a_supported_request_has_no_refusal_and_no_alternatives():
    assert refusal_reason(2, {"BED": 2, "BATH": 2, "KIT": 1, "LIV": 1}) is None
    assert alternatives(2, {"BED": 2, "BATH": 2, "KIT": 1, "LIV": 1}) == []


@pytest.mark.parametrize("floors,counts,fragment", [
    (4, {"BED": 1}, "1 to 3 floors"),
    (1, {}, "at least one room"),
    (1, {"BED": 9}, "At most 8 bedrooms"),
    (1, {"BED": 1, "KIT": 3}, "At most 2 kitchens"),
    (1, {"BED": 1, "BALC": 1}, "upper floors"),
    (1, {"BED": 1, "BATH": 3}, "2 bathrooms per bedroom"),
])
def test_refusal_reasons_are_plain_sentences(floors, counts, fragment):
    assert fragment in refusal_reason(floors, counts)


def test_two_kitchens_in_a_two_floor_building_suggests_one():
    floors, counts = _mix(2, 3, 3, 2, 3)   # the nearest supported mix is one kitchen
    assert refusal_reason(floors, counts)
    first = alternatives(floors, counts)[0]
    assert first["counts"]["KIT"] == 1 and first["floors"] == 2
    assert "1 kitchen instead of 2" in first["change"]


def test_too_many_bathrooms_suggests_more_bedrooms_or_fewer_bathrooms():
    changes = " | ".join(a["change"] for a in alternatives(1, {"BED": 3, "BATH": 7, "KIT": 1, "LIV": 1}))
    assert "4 bedrooms instead of 3" in changes or "6 bathrooms instead of 7" in changes


def test_every_refused_mix_gets_only_supported_alternatives_that_keep_requested_types():
    """Every mix the generator refuses (50 from 23 Oct, 42 from the 13 Dec whole-space sweep, 7 for one living-room count): whatever is offered is itself supported and keeps what was asked for."""
    with open(UNSUPPORTED) as fh:
        mixes = json.load(fh)
    assert len(mixes) == 99            # 50 (23 Oct) + 42 (13 Dec sweep) + 7 one-floor mixes that fail for one living-room count
    offered = 0
    for row in mixes:
        f, counts = _mix(*row)         # the 7 with six fields carry the living-room count
        assert refusal_reason(f, counts), (f, counts)
        options = alternatives(f, counts)
        assert [o["distance"] for o in options] == sorted(o["distance"] for o in options)
        for o in options:
            assert refusal_reason(o["floors"], o["counts"]) is None, o
            for room in ("BED", "BATH", "KIT"):
                if counts.get(room, 0):
                    assert o["counts"].get(room, 0) >= 1, (counts, o)
        offered += bool(options)
    assert offered == len(mixes)   # every refusal gets a way forward


@pytest.mark.parametrize("floors,counts", [
    (1, {"BATH": 1, "KIT": 1, "LIV": 1}),            # no bedroom
    (1, {"BED": 2, "KIT": 1, "LIV": 1}),             # no bathroom
    (2, {"BED": 2, "BATH": 2, "LIV": 1}),            # no kitchen
])
def test_a_building_needs_a_bedroom_a_bathroom_and_a_kitchen(floors, counts):
    assert "at least one bedroom, one bathroom and one kitchen" in refusal_reason(floors, counts)
    options = alternatives(floors, counts)
    assert options and all(refusal_reason(o["floors"], o["counts"]) is None for o in options)


def test_living_room_counts():
    base = {"BED": 3, "BATH": 2, "KIT": 1}
    assert refusal_reason(1, {**base, "LIV": 1}) is None
    assert refusal_reason(1, {**base, "LIV": 4}) is None
    assert "1 to 4 living rooms" in refusal_reason(1, {**base, "LIV": 5})
    assert "1 to 4 living rooms" in refusal_reason(1, {**base, "LIV": 0})
    assert "exactly one living room per floor" in refusal_reason(2, {**base, "LIV": 2})
