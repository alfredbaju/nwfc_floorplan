"""Why a request is refused, and the nearest requests that are supported.

The refused room mixes (data/unsupported_requests.json) and the numeric limits used to end in a dead-end error.
``alternatives`` searches the neighbourhood of a refused request (one or two small changes) so the app can offer
"try one kitchen" as a button. ``refusal_reason`` is the single definition of "refused" shared by the app.

Everything here uses ``multi_floor.unsupported_reason`` and its limits, so a suggestion is never itself refused.
"""

import itertools
from typing import Dict, List, Optional

from multi_floor import MAX_LIVING_ROOMS_ONE_FLOOR, MAX_ROOM_COUNTS, unsupported_reason

NAMES = {"BED": ("bedroom", "bedrooms"), "BATH": ("bathroom", "bathrooms"), "KIT": ("kitchen", "kitchens"),
         "BALC": ("balcony", "balconies")}
_TUNED = ("BED", "BATH", "KIT", "BALC")


def refusal_reason(num_floors: int, counts: Dict[str, int]) -> Optional[str]:
    """None if the request is supported, else a sentence saying why not."""
    if not 1 <= num_floors <= 3:
        return "Only 1 to 3 floors are supported."
    if sum(counts.get(k, 0) for k in ("BED", "BATH", "KIT", "LIV", "BALC")) == 0:
        return "Request at least one room."
    for room, limit in MAX_ROOM_COUNTS.items():
        if counts.get(room, 0) > limit:
            return f"At most {limit} {NAMES[room][1]} are supported."
    if num_floors == 1 and counts.get("BALC", 0):
        return "Balconies only go on upper floors."
    if counts.get("BED", 0) and counts.get("BATH", 0) > 2 * counts["BED"]:
        return "A bathroom must sit against a bedroom: at most 2 bathrooms per bedroom are supported."
    if min(counts.get("BED", 0), counts.get("BATH", 0), counts.get("KIT", 0)) < 1:
        return "Every building needs at least one bedroom, one bathroom and one kitchen."
    living = counts.get("LIV", 1)
    if num_floors > 1 and living != 1:
        return "A multi-floor building has exactly one living room per floor."
    if num_floors == 1 and not 1 <= living <= MAX_LIVING_ROOMS_ONE_FLOOR:
        return f"A one-floor building has 1 to {MAX_LIVING_ROOMS_ONE_FLOOR} living rooms."
    why = unsupported_reason(num_floors, counts)
    return why[0].upper() + why[1:] + "." if why else None


def _plural(room: str, n: int) -> str:
    return f"{n} {NAMES[room][0] if n == 1 else NAMES[room][1]}"


def describe_change(old: Dict[str, int], new: Dict[str, int], old_floors: int, new_floors: int) -> str:
    """A short phrase such as '1 kitchen instead of 2' or '3 floors instead of 2'."""
    bits = []
    if new_floors != old_floors:
        bits.append(f"{new_floors} floor{'s' if new_floors != 1 else ''} instead of {old_floors}")
    for room in _TUNED:
        a, b = old.get(room, 0), new.get(room, 0)
        if a != b:
            bits.append(f"{_plural(room, b)} instead of {a}")
    return ", ".join(bits)


def alternatives(num_floors: int, counts: Dict[str, int], max_results: int = 3) -> List[dict]:
    """The closest supported requests to a refused one, best first.

    Looks at every request reached by changing one or two of the tunable counts by 1 or 2 (and the floor count
    by 1), never dropping a bedroom, bathroom or kitchen that was asked for. The distance is the total change, floors counting double; ties keep the earlier-listed change.
    Returns dicts ``{"floors", "counts", "change", "distance"}``; an empty list if nothing nearby is supported
    (or the request is already supported).
    """
    if refusal_reason(num_floors, counts) is None:
        return []
    deltas = [(room, d) for room in _TUNED for d in (-1, 1, -2, 2)]
    deltas += [("floors", -1), ("floors", 1)]
    seen, found = set(), []
    for n_changes in (1, 2):
        for combo in itertools.combinations(deltas, n_changes):
            if len({k for k, _ in combo}) < n_changes:
                continue   # two changes to the same count are the same as one bigger change
            floors, new = num_floors, dict(counts)
            for k, d in combo:
                if k == "floors":
                    floors += d
                else:
                    new[k] = new.get(k, 0) + d
            if any(v < 0 for v in new.values()):
                continue
            if any(counts.get(r, 0) >= 1 and new.get(r, 0) < 1 for r in ("BED", "BATH", "KIT")):
                continue   # never "fix" a request by dropping a room type that was asked for
            if floors == 1:
                new.pop("BALC", None)
            if floors > 1:
                new["LIV"] = 1   # one living room per floor in a building
            key = (floors, tuple(sorted(new.items())))
            if key in seen or refusal_reason(floors, new) is not None:
                continue
            seen.add(key)
            dist = sum(abs(d) * (2 if k == "floors" else 1) for k, d in combo)
            found.append({"floors": floors, "counts": {k: v for k, v in new.items() if v or k == "LIV"},
                          "change": describe_change(counts, new, num_floors, floors), "distance": dist})
    found.sort(key=lambda r: (r["distance"], r["change"]))
    return found[:max_results]
