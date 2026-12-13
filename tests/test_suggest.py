"""Nearest-supported-request hints for refused room mixes."""

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from suggest import alternatives, refusal_reason

UNSUPPORTED = os.path.join(os.path.dirname(__file__), "..", "data", "unsupported_requests.json")


def _mix(floors, bed, bath, kit, balc):
    counts = {"BED": bed, "BATH": bath, "KIT": kit, "LIV": 1}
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
    """Every mix the generator refuses (50 from 23 Oct plus 42 from the 13 Dec whole-space sweep): whatever is offered is itself supported and keeps what was asked for."""
    with open(UNSUPPORTED) as fh:
        mixes = json.load(fh)
    assert len(mixes) == 92
    offered = 0
    for floors, bed, bath, kit, balc in mixes:
        f, counts = _mix(floors, bed, bath, kit, balc)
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
