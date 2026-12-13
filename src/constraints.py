"""Layout rules as explicit, named, testable constraints.

Each rule is a small class that inspects a `FloorPlan` and reports
`Violation`s. Rules are either

* **hard**: a plan that breaks one is invalid (room counts, connectivity,
  the geometric rules the generator enforces), or
* **soft**: a plan that breaks one is merely worse (aspect ratios, one door
  per room); soft rules feed a 0-100 quality score.

`validate_floorplan` runs a rule set against a plan and returns a
`ValidationReport`; `validate_building` adds the rules that span floors
(staircase alignment, total room counts, no ground-floor balcony).

The generator (zoning.py) enforces most of these while it builds a plan but
does not use this module; this is an independent re-check on the *finished*
tile grid. That independence is the point: it is how the generator is
measured, benchmarked and regression-tested.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

from floorplan import CORRIDOR_TYPES, FloorPlan, Room

# Types whose count is checked per floor. Building totals leave out LIV:
# there is one living room on EVERY floor by design.
ROOM_TYPES_COUNTED = ("BED", "BATH", "KIT", "LIV", "BALC")
BUILDING_COUNTED = ("BED", "BATH", "KIT", "BALC")
RECTANGULAR_TYPES = ("BED", "BATH", "KIT", "LIV")


class Severity(str, Enum):
    HARD = "hard"
    SOFT = "soft"


@dataclass(frozen=True)
class Violation:
    constraint: str
    severity: Severity
    message: str
    rooms: Tuple[int, ...] = ()
    penalty: float = 1.0  # 0..1: how badly a soft rule is broken (hard rules: 1)


@dataclass
class Requirements:
    """What the plan was asked for. Everything is optional: rules whose
    input is missing are skipped."""

    room_counts: Optional[Dict[str, int]] = None  # for this floor
    corridor_cap: float = 0.24  # max corridor share of the grid
    max_living_share: float = 0.30
    max_kitchen_share: float = 0.20
    min_bedroom_share: float = 0.25
    min_living_share: float = 0.10
    min_bedroom_ratio: float = 1.25   # a bedroom's long side : short side
    max_bedroom_ratio: float = 1.5
    max_suites_per_edge: int = 2
    min_aspect_ratio: float = 0.30


class Constraint:
    name: str = ""
    severity: Severity = Severity.HARD
    weight: float = 1.0  # relevance in the quality score (soft rules)
    description: str = ""

    def check(self, plan: FloorPlan, req: Requirements) -> List[Violation]:
        raise NotImplementedError

    def _v(self, message: str, rooms: Iterable[int] = (), penalty: float = 1.0) -> Violation:
        return Violation(self.name, self.severity, message, tuple(rooms), penalty)


_REGISTRY: List[Constraint] = []


def register(cls):
    """Class decorator adding an instance of the rule to the default set."""
    _REGISTRY.append(cls())
    return cls


def default_constraints() -> List[Constraint]:
    return list(_REGISTRY)


# --------------------------------------------------------------- hard rules


@register
class RoomCounts(Constraint):
    name = "room_counts"
    description = "Exactly the requested number of bedrooms, bathrooms, kitchens, living rooms and balconies."

    def check(self, plan, req):
        if not req.room_counts:
            return []
        actual = plan.room_counts()
        return [
            self._v(f"{rt}: requested {want}, found {actual.get(rt, 0)}")
            for rt, want in req.room_counts.items()
            if rt in ROOM_TYPES_COUNTED and actual.get(rt, 0) != want
        ]


@register
class RoomsRectangular(Constraint):
    name = "rooms_rectangular"
    description = "Bedrooms, bathrooms, the kitchen and the living room are solid rectangles."

    def check(self, plan, req):
        return [self._v(f"{r.type} {r.id} is not a solid rectangle", [r.id])
                for r in plan.rooms_of_type(*RECTANGULAR_TYPES) if not r.is_rectangular]


@register
class LivingRoomOnEdge(Constraint):
    name = "living_on_edge"
    description = "The living room touches the building's outer edge."

    def check(self, plan, req):
        return [self._v(f"living room {r.id} is not on the edge", [r.id])
                for r in plan.rooms_of_type("LIV") if not r.touches_edge(plan.rows, plan.cols)]


@register
class CorridorConnected(Constraint):
    name = "corridor_connected"
    description = "The corridor (with the entrance) is one connected piece."

    def check(self, plan, req):
        cells = plan.corridor_cells()
        if not cells:
            return []
        pieces = _components(cells)
        if pieces <= 1:
            return []
        return [self._v(f"corridor is in {pieces} pieces")]


@register
class CorridorShare(Constraint):
    name = "corridor_share"
    description = "The corridor is at most the configured share of the floor (default 24%)."

    def check(self, plan, req):
        share = plan.share_of(*CORRIDOR_TYPES)
        if share <= req.corridor_cap:
            return []
        return [self._v(f"corridor is {100 * share:.1f}% of the floor (cap {100 * req.corridor_cap:.0f}%)")]


@register
class BedroomProportions(Constraint):
    name = "bedroom_ratio"
    description = "Every bedroom's long side is 1.25 to 1.5 times its short side (measured on the finished tiles)."

    def check(self, plan, req):
        out = []
        for room in plan.rooms_of_type("BED"):
            r0, r1, c0, c1 = room.bbox
            rows, cols = r1 - r0 + 1, c1 - c0 + 1
            ratio = max(rows, cols) / min(rows, cols)
            if not req.min_bedroom_ratio - 1e-9 <= ratio <= req.max_bedroom_ratio + 1e-9:
                out.append(self._v(f"bedroom {room.id} is {max(rows, cols)}x{min(rows, cols)} tiles: ratio {ratio:.2f} "
                                   f"(must be {req.min_bedroom_ratio:g} to {req.max_bedroom_ratio:g})", [room.id]))
        return out


@register
class KitchenShare(Constraint):
    name = "kitchen_share"
    description = "The kitchen is at most the configured share of the floor (default 20%)."

    def check(self, plan, req):
        share = plan.share_of("KIT")
        if share <= req.max_kitchen_share:
            return []
        return [self._v(f"kitchen is {100 * share:.1f}% of the floor (cap {100 * req.max_kitchen_share:.0f}%)")]


@register
class LivingMinimum(Constraint):
    name = "living_minimum"
    description = "The living room is at least the configured share of the floor (default 10%)."

    def check(self, plan, req):
        if not plan.rooms_of_type("LIV"):
            return []
        share = plan.share_of("LIV")
        if share >= req.min_living_share:
            return []
        return [self._v(f"living room is {100 * share:.1f}% of the floor (minimum {100 * req.min_living_share:.0f}%)")]


@register
class BedroomShare(Constraint):
    name = "bedroom_share"
    description = "The bedrooms together are at least the configured share of the floor (default 25%)."

    def check(self, plan, req):
        if not plan.rooms_of_type("BED"):
            return []
        share = plan.share_of("BED")
        if share >= req.min_bedroom_share:
            return []
        return [self._v(f"bedrooms are {100 * share:.1f}% of the floor (minimum {100 * req.min_bedroom_share:.0f}%)")]


@register
class StairsTouchCorridorOnly(Constraint):
    name = "stairs_corridor_only"
    description = "A staircase touches corridor only (and other stair cells)."

    def check(self, plan, req):
        adjacency = plan.adjacency()
        out = []
        for stair in plan.rooms_of_type("STAIR"):
            bad = [plan.room(n) for n in adjacency[stair.id] if plan.room(n).type not in CORRIDOR_TYPES + ("STAIR",)]
            if bad:
                out.append(self._v(f"staircase {stair.id} touches {sorted({b.type for b in bad})}",
                                   [stair.id] + [b.id for b in bad]))
        return out


@register
class BathroomsUniformSize(Constraint):
    name = "bathrooms_uniform"
    description = "All bathrooms on a floor have the same dimensions."

    def check(self, plan, req):
        baths = plan.rooms_of_type("BATH")
        sizes = {tuple(sorted((b.height, b.width))) for b in baths}
        if len(sizes) <= 1:
            return []
        return [self._v(f"bathroom sizes differ: {sorted(sizes)}", [b.id for b in baths])]


@register
class BathroomsFlushWithBedroom(Constraint):
    name = "bathrooms_flush"
    description = "Every bathroom lines up with a full side of a bedroom it touches."

    def check(self, plan, req):
        adjacency = plan.adjacency()
        out = []
        for bath in plan.rooms_of_type("BATH"):
            beds = [plan.room(n) for n in adjacency[bath.id] if plan.room(n).type == "BED"]
            if not any(_flush(bath, bed) for bed in beds):
                out.append(self._v(f"bathroom {bath.id} is not flush with a bedroom", [bath.id]))
        return out


@register
class BathroomContacts(Constraint):
    name = "bathroom_contacts"
    description = "Bathrooms touch only bedrooms, other bathrooms and corridor."

    def check(self, plan, req):
        adjacency = plan.adjacency()
        allowed = ("BED", "BATH") + CORRIDOR_TYPES
        out = []
        for bath in plan.rooms_of_type("BATH"):
            bad = [plan.room(n) for n in adjacency[bath.id] if plan.room(n).type not in allowed]
            if bad:
                out.append(self._v(f"bathroom {bath.id} touches {sorted({b.type for b in bad})}",
                                   [bath.id] + [b.id for b in bad]))
        return out


@register
class KitchenIsolated(Constraint):
    name = "kitchen_isolated"
    description = "The kitchen never touches a bedroom, bathroom or the living room."

    def check(self, plan, req):
        adjacency = plan.adjacency()
        out = []
        for kit in plan.rooms_of_type("KIT"):
            bad = [plan.room(n) for n in adjacency[kit.id] if plan.room(n).type in ("BED", "BATH", "LIV")]
            if bad:
                out.append(self._v(f"kitchen {kit.id} touches {sorted({b.type for b in bad})}",
                                   [kit.id] + [b.id for b in bad]))
        return out


@register
class BedroomsNotTouchingLiving(Constraint):
    name = "bedroom_living_apart"
    description = "A bedroom never touches the living room."

    def check(self, plan, req):
        adjacency = plan.adjacency()
        return [self._v(f"bedroom {bed.id} touches the living room", [bed.id])
                for bed in plan.rooms_of_type("BED")
                if any(plan.room(n).type == "LIV" for n in adjacency[bed.id])]


@register
class BalconyOnExterior(Constraint):
    name = "balcony_on_exterior"
    description = "Every balcony touches the building's outer wall."

    def check(self, plan, req):
        return [self._v(f"balcony {b.id} is not on the exterior wall", [b.id])
                for b in plan.rooms_of_type("BALC") if not b.touches_edge(plan.rows, plan.cols)]


@register
class AllRoomsReachable(Constraint):
    name = "all_rooms_reachable"
    description = "Every room can be reached from the entrance (ground floor) or the staircase (upper floors)."

    def check(self, plan, req):
        if not plan.has_connections:
            return []
        starts = [r.id for r in plan.rooms_of_type("ENT")] or [r.id for r in plan.rooms_of_type("STAIR")]
        if not starts:
            return [self._v("no entrance or staircase to start from")]
        reached = plan.reachable_from(starts)
        missing = [r for r in plan.rooms if r.type != "EXT" and r.id not in reached]
        return [self._v(f"{r.type} {r.id} cannot be reached", [r.id]) for r in missing]


@register
class NoIsolatedRooms(Constraint):
    name = "no_isolated_rooms"
    description = "Every room has at least one door, opening or link to another room."

    def check(self, plan, req):
        if not plan.has_connections:
            return []
        graph = plan.connection_graph()
        return [self._v(f"{r.type} {r.id} has no connection to any other room", [r.id])
                for r in plan.rooms if r.type != "EXT" and not graph[r.id]]


# --------------------------------------------------------------- soft rules


@register
class OneDoorPerRoom(Constraint):
    name = "one_door_per_room"
    severity = Severity.SOFT
    weight = 2.0
    description = ("Each bedroom, bathroom, kitchen and balcony has exactly one doorway. A bedroom's ensuite "
                   "bathroom and its balcony do not count against the bedroom. Doors, archways and "
                   "corridor links all count; the generator opens one cell per doorway.")

    def check(self, plan, req):
        if not plan.has_connections:
            return []
        rooms = plan.rooms_of_type("BED", "BATH", "KIT", "BALC")
        if not rooms:
            return []
        bad = []
        for room in rooms:
            exempt = ("BATH", "BALC") if room.type == "BED" else ()
            doorways = [c for c in plan.doors_of(room.id, ("D", "O", "C"))
                        if plan.room(c.room_b if c.room_a == room.id else c.room_a).type not in exempt]
            if len(doorways) != 1:
                bad.append(room)
        if not bad:
            return []
        return [self._v(f"{len(bad)} of {len(rooms)} rooms do not have exactly one doorway",
                        [r.id for r in bad], penalty=len(bad) / len(rooms))]


@register
class BalconyShape(Constraint):
    name = "balcony_shape"
    severity = Severity.SOFT
    weight = 0.5
    description = "Balconies are solid rectangles (a wrap-around L-shape is allowed but scores lower)."

    def check(self, plan, req):
        balconies = plan.rooms_of_type("BALC")
        bad = [b for b in balconies if not b.is_rectangular]
        if not bad:
            return []
        return [self._v(f"{len(bad)} of {len(balconies)} balconies are not rectangles",
                        [b.id for b in bad], penalty=len(bad) / len(balconies))]


@register
class RoomProportions(Constraint):
    name = "room_proportions"
    severity = Severity.SOFT
    weight = 1.0
    description = "Bedrooms, the kitchen, the living room and balconies are not extremely elongated."

    def check(self, plan, req):
        rooms = plan.rooms_of_type("BED", "KIT", "LIV", "BALC")
        if not rooms:
            return []
        bad = [r for r in rooms if r.aspect_ratio < req.min_aspect_ratio]
        if not bad:
            return []
        return [self._v(f"{len(bad)} of {len(rooms)} rooms are thinner than {req.min_aspect_ratio:.2f}",
                        [r.id for r in bad], penalty=len(bad) / len(rooms))]


@register
class KitchenLivingBalance(Constraint):
    name = "kitchen_living_balance"
    severity = Severity.SOFT
    weight = 1.0
    description = "The kitchen is about the size of the living room, the living room slightly larger (ratio 0.6-1.0)."

    def check(self, plan, req):
        kitchens, livings = plan.rooms_of_type("KIT"), plan.rooms_of_type("LIV")
        if not kitchens or not livings:
            return []
        ratio = sum(k.area for k in kitchens) / sum(l.area for l in livings)
        if 0.6 <= ratio <= 1.0:
            return []
        distance = 0.6 - ratio if ratio < 0.6 else ratio - 1.0
        return [self._v(f"kitchen/living area ratio is {ratio:.2f}", penalty=min(1.0, distance / 0.5))]


@register
class LivingShare(Constraint):
    name = "living_share"
    severity = Severity.SOFT
    weight = 1.0
    description = "The living room is at most the configured share of the floor (default 30%)."

    def check(self, plan, req):
        share = plan.share_of("LIV")
        if share <= req.max_living_share:
            return []
        return [self._v(f"living room is {100 * share:.1f}% of the floor",
                        penalty=min(1.0, (share - req.max_living_share) / 0.2))]


@register
class BathroomsOnEdge(Constraint):
    name = "bathrooms_on_edge"
    severity = Severity.SOFT
    weight = 1.0
    description = "Every bathroom touches the building's outer edge (easier plumbing)."

    def check(self, plan, req):
        inside = [b for b in plan.rooms_of_type("BATH") if not b.touches_edge(plan.rows, plan.cols)]
        total = len(plan.rooms_of_type("BATH"))
        return [self._v(f"bathroom {b.id} is not on the building edge", [b.id], penalty=min(1.0, 1.0 / max(1, total)) * 2)
                for b in inside]


@register
class SuitesPerEdge(Constraint):
    name = "suites_per_edge"
    severity = Severity.SOFT
    weight = 1.0
    description = "No more than two bedroom-bathroom suites along any one building edge (default 2)."

    def check(self, plan, req):
        beds = plan.rooms_of_type("BED")
        baths = plan.rooms_of_type("BATH")
        per_edge = {"top": 0, "bottom": 0, "left": 0, "right": 0}
        for bed in beds:
            cells = set(bed.cells)
            for bath in baths:   # a suite is a bedroom with the bathrooms touching it
                if any((r + dr, c + dc) in bath.cells for r, c in bed.cells for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    cells |= bath.cells
            for edge, hit in (("top", any(r == 0 for r, _ in cells)), ("bottom", any(r == plan.rows - 1 for r, _ in cells)),
                              ("left", any(c == 0 for _, c in cells)), ("right", any(c == plan.cols - 1 for _, c in cells))):
                per_edge[edge] += hit
        worst = max(per_edge.values())
        if worst <= req.max_suites_per_edge:
            return []
        edge = max(per_edge, key=per_edge.get)
        return [self._v(f"{worst} suites along the {edge} edge (at most {req.max_suites_per_edge})",
                        penalty=min(1.0, (worst - req.max_suites_per_edge) / 2))]


# ------------------------------------------------------------------ reports


@dataclass
class ValidationReport:
    floor_number: Optional[int]
    violations: List[Violation] = field(default_factory=list)
    constraints: Tuple[Constraint, ...] = ()

    @property
    def hard_violations(self) -> List[Violation]:
        return [v for v in self.violations if v.severity is Severity.HARD]

    @property
    def soft_violations(self) -> List[Violation]:
        return [v for v in self.violations if v.severity is Severity.SOFT]

    @property
    def valid(self) -> bool:
        """True when no hard rule is broken."""
        return not self.hard_violations

    @property
    def quality_score(self) -> float:
        """0-100: how well the soft rules are met (100 = no soft
        violation), weighted by each rule's `weight`. Independent of
        validity: check `valid` as well."""
        soft = [c for c in self.constraints if c.severity is Severity.SOFT]
        if not soft:
            return 100.0
        total = sum(c.weight for c in soft)
        lost = 0.0
        for c in soft:
            penalty = sum(v.penalty for v in self.violations if v.constraint == c.name)
            lost += c.weight * min(1.0, penalty)
        return 100.0 * (1.0 - lost / total)

    def per_constraint(self) -> Dict[str, dict]:
        out = {}
        for c in self.constraints:
            vs = [v for v in self.violations if v.constraint == c.name]
            out[c.name] = {"severity": c.severity.value, "passed": not vs,
                           "violations": len(vs), "penalty": min(1.0, sum(v.penalty for v in vs))}
        return out

    def summary(self) -> str:
        head = "valid" if self.valid else f"INVALID ({len(self.hard_violations)} hard violations)"
        lines = [f"floor {self.floor_number}: {head}, quality {self.quality_score:.0f}/100"]
        lines += [f"  [{v.severity.value}] {v.constraint}: {v.message}" for v in self.violations]
        return "\n".join(lines)


def validate_floorplan(plan: FloorPlan, requirements: Optional[Requirements] = None,
                       constraints: Optional[Sequence[Constraint]] = None) -> ValidationReport:
    """Run a rule set (default: every registered rule) against one floor."""
    req = requirements or Requirements()
    rules = tuple(constraints if constraints is not None else default_constraints())
    violations: List[Violation] = []
    for rule in rules:
        violations.extend(rule.check(plan, req))
    return ValidationReport(plan.floor_number, violations, rules)


@dataclass
class BuildingReport:
    floors: List[ValidationReport]
    building_violations: List[Violation]

    @property
    def valid(self) -> bool:
        return not self.building_violations and all(f.valid for f in self.floors)

    @property
    def quality_score(self) -> float:
        return sum(f.quality_score for f in self.floors) / len(self.floors) if self.floors else 100.0

    def summary(self) -> str:
        lines = [f"building: {'valid' if self.valid else 'INVALID'}, mean quality {self.quality_score:.0f}/100"]
        lines += [f"  [{v.severity.value}] {v.constraint}: {v.message}" for v in self.building_violations]
        lines += [f.summary() for f in self.floors]
        return "\n".join(lines)


def validate_building(plans: Sequence[FloorPlan], total_room_counts: Optional[Dict[str, int]] = None,
                      requirements: Optional[Requirements] = None) -> BuildingReport:
    """Validate every floor, plus the rules that span floors: total room
    counts, the staircase at the same cells on every floor, no balcony on
    the ground floor."""
    base = requirements or Requirements()
    floors = [validate_floorplan(p, replace(base, room_counts=None)) for p in plans]
    out: List[Violation] = []

    def hard(name: str, message: str) -> Violation:
        return Violation(name, Severity.HARD, message)

    if total_room_counts:
        actual: Dict[str, int] = {}
        for p in plans:
            for rt, n in p.room_counts().items():
                actual[rt] = actual.get(rt, 0) + n
        for rt, want in total_room_counts.items():
            if rt in BUILDING_COUNTED and actual.get(rt, 0) != want:
                out.append(hard("building_room_counts", f"{rt}: requested {want}, found {actual.get(rt, 0)}"))
    if len(plans) > 1:
        stairs = [frozenset(p.cells_of_type("STAIR")) for p in plans]
        if any(not s for s in stairs):
            out.append(hard("stairs_aligned", "a floor has no staircase"))
        elif len(set(stairs)) > 1:
            out.append(hard("stairs_aligned", "the staircase is not in the same place on every floor"))
        if plans[0].rooms_of_type("BALC"):
            out.append(hard("no_ground_floor_balcony", "the ground floor has a balcony"))
    return BuildingReport(floors, out)


# ------------------------------------------------------------------ helpers


def _flush(a: Room, b: Room) -> bool:
    """True if the two rooms sit side by side sharing one full side."""
    ar0, ar1, ac0, ac1 = a.bbox
    br0, br1, bc0, bc1 = b.bbox
    if (ar0, ar1) == (br0, br1) and (ac1 + 1 == bc0 or bc1 + 1 == ac0):
        return True
    return (ac0, ac1) == (bc0, bc1) and (ar1 + 1 == br0 or br1 + 1 == ar0)


def _components(cells) -> int:
    remaining = set(cells)
    pieces = 0
    while remaining:
        pieces += 1
        stack = [remaining.pop()]
        while stack:
            r, c = stack.pop()
            for n in ((r + 1, c), (r - 1, c), (r, c + 1), (r, c - 1)):
                if n in remaining:
                    remaining.discard(n)
                    stack.append(n)
    return pieces
