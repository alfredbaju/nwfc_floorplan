## Part A — Before git history (10 Jul – 17 Oct), **unverified against code**

Source: the original project log only. There is no commit history for this period, so none of these entries can be
checked against code, and no excerpts are available. Treat every item as a description of intent and reported
result. Identifier names are given only where the log named them.

**Core engine**
* {{26 Jul 14:30}} Tileset loader + baseline WFC engine (cell with fewest candidates collapses by weight; propagate; restart on contradiction). Demo and tests added. First 4×4 result exterior-heavy.
* {{5 Aug 04:21}} N-WFC added. (1) Tileset extended 16 → 58 tiles to satisfy subcompleteness (same-axis combinations 11/16, corner 8/16 before). (2) Subgrid solver: random restarts replaced by chronological backtracking (I-WFC). (3) Entrance edge code removed as an edge type; entrance became a semantic property of plain wall edges. 150/150 stress runs.
* {{6 Aug 18:43}} Validity checker: structural validity, reachability from the entrance, Layer-2 constraint-satisfaction rate; tests.
* {{8 Aug 17:42}} Renderer for floor-plan images.
* {{13 Aug 10:12}} Layer-2 propagation during generation; tile weighting (corridor/exterior tiles made rare fallbacks). Wiped by a sandbox reset, rebuilt {{13 Aug 19:04}}.
* {{14 Aug 03:45}} Experiment harness E1–E3; {{25 Aug 04:38}} E4, E5, results summary.

**Learned scorer**
* {{25 Aug 16:24}} Graph utilities; two-layer pure-NumPy scorer; training script.
* {{25 Aug 21:31}} ResPlan loader (17,000 plans); {{26 Aug 03:43}} compatibility table updated from data, excluding corridor/entrance types.

**Repair, zoning, multi-floor**
* {{27 Aug 05:25}} Connectivity repair module. Entrance-tile variants lost in a reset ({{27 Aug 11:56}}); tileset at 345 tiles.
* {{28 Aug 06:14}} Streamlit app created.
* {{29 Aug 03:04}} Entrance-count cap. {{29 Aug 14:06}} Zoning module created (first macro planner).
* {{29 Aug 16:39}} Layer 2 forbids corridor/open edges between two non-corridor rooms; retry strategy adjusted; wall-cleanup module added; tileset 710 tiles.
* {{29 Aug 17:40}} Multi-floor module (up to 3 floors, staircase alignment).
* {{30 Aug 04:38}} Totals applied across floors; one living room per floor; doors only room-to-corridor; door module {{30 Aug 04:42}}.
* 30 Aug (07:19–09:11 UTC): door highlighting; wall gaps; duplicate entrance; kitchen/living open paths; kitchen on the edge; corridors kept connected; bathroom ≤ 50% of bedroom and bedroom-adjacent; living larger than corridor; 5+ bedrooms.
* {{30 Aug 14:48}} Post-processing order changed so the entrance border step runs after room-connection enforcement.

**Rules and features**
* {{31 Aug 13:54}} Tests for balcony, second entrance, kitchen isolation; {{31 Aug 15:14}} balconies upper floors only.
* {{1 Sep 13:39}} Larger balconies for floors with fewer than 3 bedrooms; PDF export; {{1 Sep 19:40}} larger balconies when corridor > 30%.
* By {{2 Sep 13:11}}: ~4,500 source lines, 85 tests, tileset 1,968 tiles (date reached not recorded).
* {{4 Sep 12:30}} Rule set v2: corridor ≤ 20%; balcony area tied to living; bedrooms/bathrooms identical per floor; kitchen ≥ 15% with second entrance; kitchen and stairs on the edge.
* {{5 Sep 06:03}} Bathroom ≤ 40% of bedroom. {{5 Sep 10:04}} Rule set v3: bathroom adjacent to bedroom and sharing width; rectangles/L-shapes only.
* 5–6 Sep Footprint-growing rewritten: solid near-square rectangle, then L-shape, then free-form; shape-quality comparison.
* {{12 Sep 19:28}} Bedroom width ≥ 30% of length. {{13 Sep 14:09}} Bathroom/bedroom shared-dimension logic rewritten.
* {{13 Sep 15:07}} 2-cell same-type separation buffer; kitchen and staircase placed earlier; entrance-adjacent living room guarantee restored; retry-loop cut-off fixed; hard ceiling of 6 subgrids per bedroom/bathroom.

**Reserved-slot placement (dense requests)**
* {{13 Sep 20:02}} `dense_placement.py` created (isolated module, one narrow switch). Iterations: stacked blocks → shelf packing → bedroom+bathroom suites.
* {{14 Sep 15:42}}–{{14 Sep 16:55}} Integrated: trigger bed+bath ≥ 6; packer routes around the pinned staircase; one-column margin; shipped {{14 Sep 16:55}}.
* 14–17 Sep: border-and-adjacent kitchen–living preference (later reversed); suite reserved before the corridor spine on floors with ≤ 2 bedrooms (upper-floor adjacency 25% → 75%); two bathroom-stacking attempts reverted.

**Sizing**
* {{17 Sep 09:36}} Corridor growth loop in the dense path; living-room growth capped after runaway sizes; 38% corridor relaxation removed.
* {{17 Sep 14:09}}–{{17 Sep 14:15}} Sizes re-validated against the grid actually used (shared multi-floor grid).
* {{17 Sep 16:09}} Bedrooms sized to 50% of the floor (normal path); kitchen = living; kitchen filters (not between bedrooms, far from living). A scripted edit deleted the dense branch and was restored the same day.
* 17–24 Sep: aspect-ratio floor ≈ 0.667 for bedrooms and living; ground-floor-only kitchen/living tried and reverted; kitchen seed rule broadened; balcony-dominance rewrite reverted; 30% living cap in both sizing functions; edge-strip balcony grower; dense-floor time multiplier 5 → 2; living+balcony cap for Layer-2 solvability.

**Planner overhaul (not shipped at the time)**
* 5–6 Oct Candidate: macro-plan scoring with best-of-N (40 plans per attempt); kitchen reserved as a corner rectangle with a corridor ring (`_reserve_kitchen_with_corridor_ring`); probe-based feasible sizing; larger bedrooms on 1–2 bedroom floors; balcony-before-living growth on upper floors.
* By 17 Oct: solver copies contained a door look-ahead (`_door_ok`, `_tile_room_types_for_assignment`, room types passed into the subgrid solver); origin unrecorded.

