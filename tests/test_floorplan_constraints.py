"""Unit tests for the FloorPlan model and the constraint rules, on small
hand-drawn plans, plus one end-to-end check against the generator."""
import json

import pytest

from constraints import (
    BuildingReport,
    Requirements,
    Severity,
    default_constraints,
    validate_building,
    validate_floorplan,
)
from floorplan import Connection, FloorPlan

TYPES = {"b": "BED", "t": "BATH", "K": "KIT", "L": "LIV", "B": "BALC", "S": "STAIR", ".": "COR", "E": "ENT"}


def plan(*rows, floor=None):
    return FloorPlan.from_type_grid([[TYPES[ch] for ch in row] for row in rows], floor)


def failed(p, **req):
    """Names of the constraints a plan violates. The corridor cap is off
    unless a test sets it: these tiny hand-drawn plans are mostly corridor."""
    req.setdefault("corridor_cap", 1.0)
    req.setdefault("min_bedroom_ratio", 0.0)   # hand-drawn bedrooms are not proportioned; the ratio rule has its own test
    req.setdefault("max_bedroom_ratio", 99.0)
    report = validate_floorplan(p, Requirements(**req))
    return {v.constraint for v in report.violations}


# A small plan that satisfies every geometric rule.
GOOD = plan(
    "bbtt.LL",
    "bbtt.LL",
    "....E..",
    "bbtt.KK",
    "bbtt.KK",
)


# ------------------------------------------------------------------ model


def test_rooms_and_geometry():
    p = plan("bb.", "bb.", "..L")
    assert p.room_counts() == {"BED": 1, "COR": 2, "LIV": 1}  # the two corridor pieces do not touch
    bed = p.rooms_of_type("BED")[0]
    assert (bed.area, bed.bbox, bed.is_rectangular) == (4, (0, 1, 0, 1), True)
    assert bed.aspect_ratio == 1.0
    assert bed.touches_edge(3, 3)


def test_l_shape_is_not_rectangular_and_thin_room_has_low_aspect():
    p = plan("bb.", "b..")
    assert not p.rooms_of_type("BED")[0].is_rectangular
    thin = plan("bbbbbb")
    assert thin.rooms[0].aspect_ratio == pytest.approx(1 / 6)


def test_adjacency_is_physical_contact():
    p = plan("bt.", "..L")
    names = {r.id: r.type for r in p.rooms}
    adj = p.adjacency()
    bed = p.rooms_of_type("BED")[0].id
    assert {names[n] for n in adj[bed]} == {"BATH", "COR"}
    liv = p.rooms_of_type("LIV")[0].id
    assert {names[n] for n in adj[liv]} == {"COR"}


def test_connection_graph_and_reachability():
    p = plan("bE.", "..L")
    ids = {r.type: r.id for r in p.rooms}
    p.connections = (Connection("D", (0, 0), (1, 0), ids["BED"], ids["COR"]),
                     Connection("C", (0, 1), (0, 2), ids["ENT"], ids["COR"]))
    p.has_connections = True
    # ENT-COR and BED-COR are linked; LIV is not
    reached = p.reachable_from([ids["ENT"]])
    assert reached == {ids["ENT"], ids["COR"], ids["BED"]}
    assert len(p.doors_of(ids["BED"])) == 1


def test_to_dict_is_json_serialisable():
    d = GOOD.to_dict()
    assert json.loads(json.dumps(d))["rooms"]
    assert d["rows"] == 5 and d["cols"] == 7


# ------------------------------------------------------------ hard rules


def test_good_plan_has_no_hard_violations():
    report = validate_floorplan(GOOD, Requirements(room_counts={"BED": 2, "BATH": 2, "KIT": 1, "LIV": 1},
                                                    corridor_cap=0.4, min_bedroom_share=0.2,
                                                    min_bedroom_ratio=0.0, max_bedroom_ratio=99.0))   # hand-drawn: 8 of 35 cells are bedroom
    assert report.valid, report.summary()


def test_room_counts():
    assert "room_counts" in failed(GOOD, room_counts={"BED": 3})
    assert "room_counts" not in failed(GOOD, room_counts={"BED": 2})


def test_rooms_rectangular():
    assert "rooms_rectangular" in failed(plan("bb.", "b..", "..."))


def test_living_on_edge():
    assert "living_on_edge" in failed(plan(".....", ".LLL.", "....."))
    assert "living_on_edge" not in failed(GOOD)


def test_corridor_connected_and_share():
    assert "corridor_connected" in failed(plan(".b.", "bbb", ".b."))
    assert "corridor_connected" not in failed(GOOD)
    assert "corridor_share" in failed(plan("....", "...b"), corridor_cap=0.5)
    assert "corridor_share" not in failed(plan("....", "...b"), corridor_cap=0.9)


def test_stairs_touch_corridor_only():
    assert "stairs_corridor_only" in failed(plan("Sb.", "..."))
    assert "stairs_corridor_only" not in failed(plan("S..", "..b"))


def test_bathrooms_uniform_and_flush():
    assert "bathrooms_uniform" in failed(plan("bbtt.", "bbtt.", ".....", "bbt..", "bbt.."))
    assert "bathrooms_flush" in failed(plan("bbt.", "bb..", "...."))  # bath shorter than bedroom
    assert "bathrooms_flush" in failed(plan("t...", "...."))          # touches no bedroom
    assert "bathrooms_flush" not in failed(GOOD)


def test_bathroom_contacts():
    assert "bathroom_contacts" in failed(plan("bbtL", "bb.."))
    assert "bathroom_contacts" not in failed(GOOD)


def test_kitchen_isolated_and_bedroom_living_apart():
    assert "kitchen_isolated" in failed(plan("bbK.", "bb.."))
    assert "kitchen_isolated" in failed(plan("KL..", "...."))
    assert "kitchen_isolated" not in failed(GOOD)
    assert "bedroom_living_apart" in failed(plan("bL..", "...."))
    assert "bedroom_living_apart" not in failed(GOOD)


def test_balcony_on_exterior():
    assert "balcony_on_exterior" in failed(plan(".....", "..B..", "....."))
    assert "balcony_on_exterior" not in failed(plan("B....", "....."))


def test_reachability_and_isolation_need_connections():
    # plans built from types alone know nothing about doors: rules are skipped
    assert not {"all_rooms_reachable", "no_isolated_rooms"} & failed(GOOD)
    p = plan("bE.", "..L")
    ids = {r.type: r.id for r in p.rooms}
    p.connections = (Connection("C", (0, 1), (0, 2), ids["ENT"], ids["COR"]),)
    p.has_connections = True
    names = {v.constraint for v in validate_floorplan(p).violations}
    assert {"all_rooms_reachable", "no_isolated_rooms"} <= names


# ------------------------------------------------------------ soft rules


def test_clean_plan_scores_higher_than_flawed_one():
    flawed = plan("bbbbbbbb", "........", "K.....LL")
    assert validate_floorplan(GOOD).quality_score > validate_floorplan(flawed).quality_score


def test_soft_violation_does_not_invalidate():
    thin = plan("bbbbbbbb", "........")
    report = validate_floorplan(thin, Requirements(corridor_cap=1.0, min_bedroom_ratio=0.0, max_bedroom_ratio=99.0))
    assert report.valid
    assert {v.constraint for v in report.soft_violations} == {"room_proportions"}
    assert 0 < report.quality_score < 100


def test_kitchen_living_balance_and_living_share():
    big_kitchen = plan("KKKK.L", "KKKK..")
    assert "kitchen_living_balance" in failed(big_kitchen)
    assert "living_share" in failed(plan("LLLL", "LLL."), max_living_share=0.3)


def test_one_door_per_room_is_soft_and_needs_doors():
    p = plan("bE.", "..L")
    ids = {r.type: r.id for r in p.rooms}
    p.has_connections = True
    p.connections = (Connection("D", (0, 0), (1, 0), ids["BED"], ids["COR"]),)
    assert "one_door_per_room" not in {v.constraint for v in validate_floorplan(p).violations}
    p.connections = ()
    report = validate_floorplan(p)
    v = [x for x in report.violations if x.constraint == "one_door_per_room"][0]
    assert v.severity is Severity.SOFT


def test_ensuite_bathroom_and_balcony_do_not_count_against_the_bedroom():
    p = plan("tbB", ".K.")
    ids = {r.type: r.id for r in p.rooms}
    cor, bed, bath, bal, kit = (ids[t] for t in ("COR", "BED", "BATH", "BALC", "KIT"))
    p.has_connections = True

    def rooms_flagged(*links):
        p.connections = tuple(Connection(kind, (0, 0), (1, 1), a, b) for kind, a, b in links)
        found = [v for v in validate_floorplan(p).violations if v.constraint == "one_door_per_room"]
        return set(found[0].rooms) if found else set()

    # bedroom: one corridor door plus ensuite and balcony; bathroom and balcony: only the bedroom; kitchen: one opening
    assert rooms_flagged(("D", bed, cor), ("D", bed, bath), ("O", bed, bal), ("O", kit, cor)) == set()
    # a second corridor door flags the bedroom; a corridor door on the ensuite bathroom flags the bathroom
    assert rooms_flagged(("D", bed, cor), ("D", bed, cor), ("D", bed, bath), ("O", bed, bal), ("O", kit, cor)) == {bed}
    assert bath in rooms_flagged(("D", bed, cor), ("D", bed, bath), ("D", bath, cor), ("O", bed, bal), ("O", kit, cor))


def test_every_constraint_is_documented_and_unique():
    rules = default_constraints()
    assert len({r.name for r in rules}) == len(rules)
    assert all(r.name and r.description for r in rules)


# --------------------------------------------------------------- building


def test_building_rules():
    loose = Requirements(corridor_cap=1.0, min_bedroom_share=0.0, max_kitchen_share=1.0,
                         min_bedroom_ratio=0.0, max_bedroom_ratio=99.0)   # tiny hand-drawn plans
    a = plan("S..", "..b", floor=1)
    b = plan("S..", "..b", floor=2)
    ok = validate_building([a, b], {"BED": 2}, loose)
    assert isinstance(ok, BuildingReport) and ok.valid

    moved = plan(".S.", "..b", floor=2)
    assert not validate_building([a, moved], None, loose).valid
    assert any(v.constraint == "building_room_counts"
               for v in validate_building([a, b], {"BED": 3}, loose).building_violations)
    with_balcony = plan("S.B", "..b", floor=1)
    assert any(v.constraint == "no_ground_floor_balcony"
               for v in validate_building([with_balcony, b], None, loose).building_violations)


def test_living_room_is_not_summed_across_floors():
    a = plan("LS.", "...", floor=1)
    b = plan("LS.", "...", floor=2)
    # one living room per floor by design: a request for LIV:1 must not fail
    assert validate_building([a, b], {"LIV": 1}).building_violations == []


# ------------------------------------------------------------- generator


def test_generated_floor_passes_every_hard_rule():
    from multi_floor import generate_multi_floor_building
    from tileset import Tileset

    tileset = Tileset.load("data/tileset_core.json")
    counts = {"BED": 3, "BATH": 2, "KIT": 1, "LIV": 1}
    floors = generate_multi_floor_building(tileset, num_floors=1, room_counts=counts, seed=1)
    p = FloorPlan.from_grid(floors[0].grid, tileset, 1)
    report = validate_floorplan(p, Requirements(room_counts=counts))
    assert p.has_connections and p.connections
    assert report.valid, report.summary()


def test_kitchen_and_bedroom_share_rules():
    big_kitchen = plan("KKKKb", "KKKKb", "....L")             # kitchen 8 of 15 cells
    assert "kitchen_share" in failed(big_kitchen)
    assert "kitchen_share" not in failed(big_kitchen, max_kitchen_share=0.6)
    small_bedroom = plan("b....", ".....", "..LL.")           # bedroom 1 of 15 cells
    assert "bedroom_share" in failed(small_bedroom)
    assert "bedroom_share" not in failed(small_bedroom, min_bedroom_share=0.05)
    assert "bedroom_share" not in failed(plan("LL.."))        # no bedroom, nothing to check
    assert "kitchen_share" not in failed(plan("bbbb", "bbbb", "LL.."))


def test_living_room_minimum_rule():
    squeezed = plan("bbbbbbbbb.", "bbbbbbbbb.", "L.........")  # living room 1 of 30 cells
    assert "living_minimum" in failed(squeezed)
    assert "living_minimum" not in failed(squeezed, min_living_share=0.01)
    assert "living_minimum" not in failed(plan("bbbb", "LLL."))
    assert "living_minimum" not in failed(plan("bbbb", "bbbb"))     # no living room, nothing to check


def test_suites_per_edge_is_a_soft_rule():
    three_on_top = plan("bbtbbtbbt", "....L....")
    assert "suites_per_edge" in failed(three_on_top)
    report = validate_floorplan(three_on_top, Requirements(corridor_cap=1.0))
    assert all(v.severity is Severity.SOFT for v in report.violations if v.constraint == "suites_per_edge")
    assert "suites_per_edge" not in failed(three_on_top, max_suites_per_edge=3)
    assert "suites_per_edge" not in failed(plan("bbtbbt", "..L..."))             # two on an edge are fine
    assert "suites_per_edge" not in failed(plan("bbt..", ".....", "bbt.L"))      # two edges, one suite each


def test_building_validation_passes_new_thresholds_to_every_floor():
    big_kitchen = plan("KKKKb", "KKKKb", "....L")
    strict = validate_building([big_kitchen], None, Requirements(max_kitchen_share=0.1))
    relaxed = validate_building([big_kitchen], None, Requirements(max_kitchen_share=0.9))
    assert any(v.constraint == "kitchen_share" for v in strict.floors[0].violations)
    assert not any(v.constraint == "kitchen_share" for v in relaxed.floors[0].violations)


@pytest.mark.parametrize("rows, cols, ok", [
    (5, 4, True),        # 1.25: the lower limit
    (3, 2, True),        # 1.5: the upper limit
    (4, 3, True),        # 1.33
    (4, 4, False),       # square
    (5, 3, False),       # 1.67
    (1, 6, False),       # a sliver
    (6, 5, False),       # 1.2
])
def test_bedroom_ratio_is_a_hard_rule_from_1_25_to_1_5(rows, cols, ok):
    p = FloorPlan.from_type_grid([["BED"] * cols for _ in range(rows)] + [["COR"] * cols], None)
    report = validate_floorplan(p, Requirements(corridor_cap=1.0, min_bedroom_share=0.0))
    flagged = [v for v in report.violations if v.constraint == "bedroom_ratio"]
    assert (not flagged) == ok
    assert all(v.severity is Severity.HARD for v in flagged)


def test_bedroom_ratio_limits_are_configurable_and_orientation_does_not_matter():
    tall = FloorPlan.from_type_grid([["BED"] * 4 for _ in range(5)] + [["COR"] * 4], None)    # 5 x 4 tiles
    wide = FloorPlan.from_type_grid([["BED"] * 5 for _ in range(4)] + [["COR"] * 5], None)    # 4 x 5 tiles
    for p in (tall, wide):
        assert "bedroom_ratio" not in {v.constraint for v in validate_floorplan(
            p, Requirements(corridor_cap=1.0, min_bedroom_share=0.0)).violations}
        assert "bedroom_ratio" in {v.constraint for v in validate_floorplan(
            p, Requirements(corridor_cap=1.0, min_bedroom_share=0.0, min_bedroom_ratio=1.3)).violations}


def test_bathrooms_on_edge_is_a_soft_rule():
    assert "bathrooms_on_edge" not in failed(plan("tbb", "tbb", "..."))       # touches the left edge
    assert "bathrooms_on_edge" in failed(plan("....", ".tb.", ".tb.", "...."))
    report = validate_floorplan(plan("....", ".tb.", ".tb.", "...."), Requirements(corridor_cap=1.0))
    assert all(v.severity is Severity.SOFT for v in report.violations if v.constraint == "bathrooms_on_edge")
