"""N-WFC Floor Plan Generator -- interactive web app.

Wraps the existing generation pipeline (tileset -> N-WFC -> repair ->
validate -> render) behind a Streamlit interface. Run with:

    streamlit run app.py

No new generation logic lives here -- this is purely a UI layer over
src/nwfc.py, src/repair.py, src/validity.py, and src/visualize.py, all
of which are already tested independently in tests/.

The generated result is kept in ``st.session_state["result"]`` and drawn by ``show_result`` on every run, so
changing any widget (the theme, the tile size, ...) redraws the plan instead of discarding it.
"""

import io
import os
import random
import sys
import time

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from tileset import Tileset  # noqa: E402
from visualize import render_floor_plan, export_figures_to_pdf, compute_area_breakdown, SCHEMATIC_NOTICE  # noqa: E402
from heuristic_model import ContextScorer  # noqa: E402
from themes import DEFAULT_THEME, THEMES, get_theme, swatch_html, theme_css, theme_names  # noqa: E402
from sharecode import ShareCode, decode as decode_share_code, encode as encode_share_code  # noqa: E402
from suggest import alternatives, refusal_reason  # noqa: E402
from exports import building_to_dict, figure_to_svg, to_json_bytes  # noqa: E402
from timed_generation import (  # noqa: E402
    HARD_LIMIT_SECONDS, Job, LayoutStore, WorkerPool, draw_random_request,
    generate as generate_within_limit,
)
from multi_floor import grid_is_cached, plan_shared_grid  # noqa: E402

DATA_PATH = os.path.join(os.path.dirname(__file__), "data", "tileset_core.json")
MODEL_PATH = os.path.join(os.path.dirname(__file__), "data", "context_scorer.npz")

st.set_page_config(page_title="N-WFC Floor Plan Generator", layout="wide")


@st.cache_resource
def load_tileset():
    return Tileset.load(DATA_PATH)


@st.cache_resource
def load_scorer():
    if os.path.exists(MODEL_PATH):
        try:
            return ContextScorer.load(MODEL_PATH)
        except Exception:
            return None
    return None


@st.cache_resource
def get_pool():
    """The worker processes that generate candidates in parallel (started once, shared by every session)."""
    return WorkerPool()


@st.cache_resource
def get_store():
    """The layouts already shown, kept on disk between sessions so they are not repeated."""
    return LayoutStore(LayoutStore.default_path())


tileset = load_tileset()
scorer = load_scorer()

# Every sidebar widget has a key, so a share code or a suggested alternative can set it from a callback.
WIDGET_DEFAULTS = {
    "theme_name": DEFAULT_THEME, "zoning": False, "floors": 1,
    "n_bed": 1, "n_bath": 1, "n_kit": 1, "n_liv": 1, "n_balc": 0, "second_ent": False,
    "auto_retry": False, "best_of": 1, "enforce_l2": True, "use_scorer": scorer is not None, "auto_repair": True,
    "seed_mode": "Random", "seed_value": 42, "tile_m": 0.3, "show_areas": False,
}
for _key, _val in WIDGET_DEFAULTS.items():
    st.session_state.setdefault(_key, _val)


def current_theme():
    return get_theme(st.session_state.get("theme_name", DEFAULT_THEME))


def theme_picker():
    """Sidebar theme chooser. Not a fragment: a theme change re-runs the app, which redraws the kept plan."""
    st.selectbox(
        "Theme", options=theme_names("dark") + theme_names("light"), key="theme_name",
        format_func=lambda n: f"{n}  ({THEMES[n].mode})",
        help="Three dark and two light themes, built from Sanzo Wada's 'A Dictionary of Color Combinations'. "
             "The floor-plan colours follow the theme.",
    )
    chosen = current_theme()
    st.markdown(theme_css(chosen) + swatch_html(chosen), unsafe_allow_html=True)
    st.caption(chosen.blurb)


def show_table(data, index=None):
    """A themed HTML table (st.dataframe is a canvas that CSS cannot recolour). ``data`` is a list of dicts, or
    a dict shown as a one-column table. Missing values show as a dash."""
    if isinstance(data, dict):
        df = pd.DataFrame.from_dict(data, orient="index", columns=[index or "value"])
    else:
        df = pd.DataFrame(data)
    st.table(df.astype(object).where(df.notna(), "–"))   # an en dash: a lone "-" would be read as a markdown bullet


# ---------------------------------------------------------------------------------------------------------------
# Share codes and suggested alternatives: both work by setting the sidebar widgets (always before they are drawn).

def _set_request_widgets(floors, counts, second_entrance, seed):
    """Put a request into the sidebar widgets, with the default options so the code reproduces the layout."""
    st.session_state.update({
        "zoning": True, "floors": floors, "n_bed": counts.get("BED", 0), "n_bath": counts.get("BATH", 0),
        "n_kit": counts.get("KIT", 0), "second_ent": bool(second_entrance),
        "auto_retry": False, "best_of": 1, "enforce_l2": True, "use_scorer": scorer is not None,
        "auto_repair": True,
    })
    if floors == 1:
        st.session_state["n_liv"] = counts.get("LIV", 0)
    else:
        st.session_state["n_balc"] = counts.get("BALC", 0)
    if seed is not None:
        st.session_state.update({"seed_mode": "Specific", "seed_value": seed})


def apply_share_code(text):
    """Load a share code into the widgets and flag an automatic Generate. Returns an error message or None."""
    try:
        code = decode_share_code(text)
    except ValueError as exc:
        return str(exc)
    if code.mode == "random":
        st.session_state.update({
            "zoning": False, "seed_mode": "Specific", "seed_value": code.seed, "auto_retry": False,
            "best_of": 1, "enforce_l2": True, "use_scorer": scorer is not None, "auto_repair": True,
        })
    else:
        _set_request_widgets(code.floors, code.counts, code.second_entrance, code.seed)
    st.session_state["autogen"] = True
    return None


def load_share_code_clicked():
    st.session_state["share_error"] = apply_share_code(st.session_state.get("share_input", ""))


def use_alternative(floors, counts):
    """Callback of a suggested-alternative button: fill the widgets with the nearby supported request."""
    _set_request_widgets(floors, counts, st.session_state.get("second_ent", False), None)
    if floors > 1:
        st.session_state["n_liv"] = 1


def choose_candidate(index):
    """Callback of 'Show this one': show another candidate of the same run."""
    res = st.session_state.get("result")
    if res and "cands" in res:
        res["chosen"] = index
        st.query_params["code"] = share_code_of(res, res["cands"][index])


def share_code_of(res, cand):
    """The exact-mode code of one candidate: the request that was planned and the seed that produced it."""
    return encode_share_code(ShareCode(mode="exact", seed=cand["seed"], floors=res["num_floors"],
                                       counts={k: v for k, v in res["room_counts"].items() if v},
                                       second_entrance=res["second_entrance"]))


# The "code" query parameter (a shared link) is loaded once per browser session, before the widgets are drawn.
if not st.session_state.get("_link_code_done"):
    st.session_state["_link_code_done"] = True   # only the first run of a session reads the address
    _link_code = st.query_params.get("code")
    if _link_code:
        st.session_state["share_error"] = apply_share_code(_link_code)

st.title("N-WFC Floor Plan Generator")
st.caption(
    "Generalizing Nested Wave Function Collapse to architectural floor-plan generation. "
    "Every option below maps directly to a tested module in this project's codebase."
)
st.info(SCHEMATIC_NOTICE)

TIME_LIMIT_SECONDS = float(os.environ.get("NWFC_TIME_LIMIT_SECONDS", HARD_LIMIT_SECONDS))   # click to finished page
SECONDS_PER_FIGURE = 1.3   # drawing one floor plan (or one thumbnail), measured for the largest 34 x 37 tile floors


def generation_budget(num_floors, shown_candidates):
    """The generation deadline in seconds: the time limit minus what drawing the page can take (one figure per
    floor, one thumbnail per candidate in a compare view, plus a margin), so click-to-page stays under the limit."""
    figures = num_floors + (shown_candidates if shown_candidates > 1 else 0)
    limit = TIME_LIMIT_SECONDS
    return max(0.5 * limit, min(limit * 5 / 6, limit - 3.0 - SECONDS_PER_FIGURE * figures))


def time_text(random_seed):
    """What the user can rely on before generating."""
    text = f"Always finishes within {TIME_LIMIT_SECONDS:.0f} s (usually 2 to 15 s)."
    if random_seed:
        text += " A random seed gives a layout that was not shown before for this request."
    return text


def show_rule_check(summary):
    """Say plainly whether every hard layout rule holds, instead of only the older structural checks."""
    hard, quality = summary["hard"], summary["quality"]
    if not hard:
        st.success(f"Independent rule check: every hard layout rule passes (quality {quality:.0f}/100).")
    else:
        st.warning(f"Independent rule check: {len(hard)} hard layout rule(s) broken (quality {quality:.0f}/100). "
                   "This is the best plan found in the time allowed; try another seed for a cleaner one.")
        with st.expander("Which rules"):
            for constraint, message in hard[:12]:
                st.write(f"- {constraint}: {message}")


with st.sidebar:
    theme_picker()
    st.divider()
    st.header("Generation Settings")

    refusal = None
    zoning_enabled = st.checkbox(
        "Control exact room counts", key="zoning",
        help="Instead of letting room counts emerge randomly, request an exact number of each room type. "
             "Uses macro-zoning: specific subgrids are dedicated to each requested room, the rest become connective corridor.",
    )

    room_counts = {}
    num_floors = 1
    second_entrance_near_kitchen = False
    auto_retry_quality = False
    best_of = 1
    if zoning_enabled:
        num_floors = st.slider("Number of floors", min_value=1, max_value=3, key="floors")

        c1, c2 = st.columns(2)
        with c1:
            room_counts["BED"] = st.number_input("Bedrooms" + (" (total)" if num_floors > 1 else ""),
                                                    min_value=1, max_value=8, step=1, key="n_bed")
            room_counts["KIT"] = st.number_input("Kitchens" + (" (total)" if num_floors > 1 else ""),
                                                    min_value=1, max_value=2, step=1, key="n_kit")
        with c2:
            room_counts["BATH"] = st.number_input("Bathrooms" + (" (total)" if num_floors > 1 else ""),
                                                     min_value=1, max_value=8, step=1, key="n_bath")
            if num_floors > 1:
                st.number_input("Living rooms", min_value=1, max_value=1, value=1, step=1, disabled=True,
                                 help="Fixed at exactly 1 per floor when building multiple floors.")
                room_counts["LIV"] = 1
            else:
                room_counts["LIV"] = st.number_input("Living rooms", min_value=1, max_value=4, step=1, key="n_liv")

        balc_col, ent_col = st.columns(2)
        with balc_col:
            if num_floors > 1:
                balcony_count = st.number_input("Balconies (upper floors only, total)", min_value=0, max_value=3,
                                                  step=1, key="n_balc")
                if balcony_count > 0:
                    room_counts["BALC"] = balcony_count
            else:
                st.number_input("Balconies", min_value=0, max_value=0, value=0, step=1, disabled=True,
                                 help="Balconies only apply to upper floors -- select 2 or more floors to enable this.")
                balcony_count = 0
        with ent_col:
            second_entrance_near_kitchen = st.checkbox(
                "2nd entrance near kitchen", key="second_ent",
                help="Adds a service/back door near the kitchen, in addition to the main entrance near the living room. "
                     "Ground floor only.",
            )
        if balcony_count > 0:
            st.caption("Balconies are placed only on upper floors (never the ground floor), on the exterior wall "
                       "with an open (no-door) connection to a living room or bedroom.")
        if second_entrance_near_kitchen:
            st.caption("A second entrance will be placed adjacent to the kitchen when possible (not guaranteed every generation).")

        auto_retry_quality = st.checkbox(
            "Auto-retry for best quality (up to 3 attempts)", key="auto_retry",
            help="Some placements (corridor unity, second entrance reaching the kitchen, balcony on the "
                 "exterior wall) are best-effort, not guaranteed on the first try. When checked, up to 2 "
                 "extra attempts are tried automatically and the best-scoring one is kept.",
        )

        best_of = st.slider(
            "Candidates to compare (best of N)", min_value=1, max_value=5, key="best_of",
            help="Generates N layouts from consecutive seeds, checks each with the independent rule checker and "
                 "keeps the best (valid first, fewest broken rules, highest quality score, least corridor). "
                 "Takes about N times as long; a table and a side-by-side view show every candidate.",
        )

        if num_floors > 1:
            st.caption(
                "Bedroom/bathroom/kitchen counts above are TOTALS across the whole building, split as evenly "
                "as possible across floors. Every floor gets exactly one living room and shares one staircase "
                "kept at the same position on every floor. Only the ground floor has a building entrance -- "
                "upper floors are reached via the staircase."
            )

        st.caption(
            "Living rooms are generated roughly 2x the area of other rooms. Every room gets exactly one "
            "connection to a corridor, never a direct connection to another room: bedrooms/bathrooms get "
            "a real door, while kitchens and living rooms get an open archway (no door). Kitchens match "
            "bedroom size. Bathrooms currently match bedroom size too -- making them smaller isn't "
            "supported yet (see known limitations)."
        )
        refusal = refusal_reason(num_floors, room_counts)
        if refusal:
            st.error(refusal)
            options = alternatives(num_floors, room_counts)
            if options:
                st.caption("Nearest supported requests (one click fills in the counts):")
            for i, option in enumerate(options):
                st.button(f"Try {option['change']}", key=f"alt{i}", on_click=use_alternative,
                          args=(option["floors"], option["counts"]), width="stretch")
        else:
            st.caption(time_text(random_seed=True))
            # the grid the generator really uses (a cached choice, so this is instant; a grid search here would freeze the page)
            if grid_is_cached(num_floors, room_counts):
                A, B = plan_shared_grid(tileset, num_floors, room_counts)
                st.caption(f"Auto-sized grid: {A}x{B} subgrids per floor (sized to keep corridors a minority of the map).")
        C = 4
    else:
        st.caption(
            "Random mode: the number of floors and of each room type is drawn at random from the supported "
            "range, then planned with the same macro-zoning as exact-count mode."
        )
        C = 4
        A = B = 0   # set once the counts are drawn
    st.divider()
    enforce_layer2 = st.checkbox(
        "Enforce room compatibility (Layer 2)", key="enforce_l2",
        help="Filters door connections to only room-type pairs the compatibility matrix allows.",
    )

    use_scorer = st.checkbox(
        "Use learned selection heuristic", key="use_scorer", disabled=scorer is None,
        help="Weights candidate tiles using the model trained on real ResPlan floor-plan data.",
    )
    if scorer is None:
        st.caption("No trained model found at data/context_scorer.npz -- run train_heuristic.py first.")

    auto_repair = st.checkbox(
        "Auto-repair connectivity", key="auto_repair",
        help="After generation, converts isolating walls into doors so every room is reachable from the entrance.",
    )

    seed_mode = st.radio("Seed", ["Random", "Specific"], horizontal=True, key="seed_mode")
    seed_value = st.number_input("Seed value", min_value=0, max_value=2_147_483_647, step=1, key="seed_value") \
        if seed_mode == "Specific" else None

    with st.expander("Load a share code"):
        st.text_input("Share code", key="share_input", placeholder="NWFC1-f1b2a1k1l1c0e0-12345-X",
                      help="A code shown under a generated plan. It sets the request and the seed, resets the "
                           "options to their defaults and generates the same layout.")
        st.button("Load code", on_click=load_share_code_clicked, width="stretch")
        if st.session_state.get("share_error"):
            st.error(st.session_state["share_error"])

    st.divider()
    st.subheader("Plan display")
    tile_m = st.number_input("Metres per tile", min_value=0.05, max_value=2.0, step=0.05, format="%.2f", key="tile_m",
                             help="The real size of one grid tile. Used for room areas on the plan and in the JSON export.")
    show_areas = st.checkbox("Show room areas on the plan", key="show_areas",
                             help="Adds each room's area in square metres under its name (tiles x metres per tile, squared).")

    generate_clicked = st.button("Generate Floor Plan", type="primary", width='stretch', disabled=bool(refusal))

if "history" not in st.session_state:
    st.session_state.history = []


def record_history(row):
    st.session_state.history.insert(0, row)
    st.session_state.history = st.session_state.history[:10]


def show_history():
    if st.session_state.history:
        st.divider()
        st.subheader("Recent generations (this session)")
        show_table(st.session_state.history)


class GenerationFailed(Exception):
    """The request could not be generated; the message is shown to the user."""


def _grid_key(grid):
    return tuple(tuple(row) for row in grid)


def run_generation(req):
    """Generate for one request (a dict of the sidebar settings) and return the result dict that ``show_result``
    draws. Raises GenerationFailed with a plain message when nothing could be generated.

    The work is done by ``timed_generation``: candidates run in parallel worker processes, the whole call ends
    within TIME_LIMIT_SECONDS of the click (workers still busy are killed), and a random-seed layout is only
    returned if it passes every hard rule (or nothing better turned up in time) and has not been shown before."""
    started = time.monotonic()
    seed_value = req["seed"]
    num_floors, room_counts = req["floors"], dict(req["counts"])
    second_entrance = req["second"]
    best_of, auto_retry = req["best_of"], req["auto_retry"]
    if req["zoning"]:
        why = refusal_reason(num_floors, room_counts)
        if why:
            raise GenerationFailed(why)

    notes = []
    if not req["zoning"]:
        # Random mode still goes through the macro planner: draw a supported request from a seed.
        draw_seed = seed_value if seed_value is not None else random.randint(0, 1_000_000)
        num_floors, room_counts = draw_random_request(random.Random(draw_seed))
        notes.append(("info", f"Random request drawn from seed {draw_seed}: {num_floors} floor(s), "
                      + ", ".join(f"{room_counts.get(k, 0)} {name}" for k, name in
                                  (("BED", "bedrooms"), ("BATH", "bathrooms"), ("KIT", "kitchens"),
                                   ("BALC", "balconies")))))
    job = Job(floors=num_floors, counts=room_counts, second_entrance=second_entrance, enforce_l2=req["enforce_l2"],
              use_scorer=bool(req["use_scorer"]) and scorer is not None, auto_repair=req["auto_repair"])
    soft_pick = auto_retry and num_floors == 1   # the soft-quality checks only exist for one floor
    want = max(best_of, 3) if soft_pick else best_of
    if soft_pick:
        sort_key = (lambda o: (o.soft[1] - o.soft[0], o.seed)) if seed_value is not None else \
                   (lambda o: (o.soft[1] - o.soft[0], o.rank_key, o.seed))
    else:
        sort_key = None
    batch = generate_within_limit(get_pool(), job, want=want, keep=best_of, fixed_seed=seed_value, store=get_store(),
                                  budget=generation_budget(num_floors, best_of), started=started, sort_key=sort_key)
    if not batch.outcomes:
        raise GenerationFailed(failure_message(batch, seed_value, num_floors))
    outcomes = batch.outcomes
    if batch.degraded:
        notes.append(("warning", "No new layout that passes every hard rule turned up within the time limit, so "
                                 "this is the best new layout found; the rule check below lists what it breaks."))
    cands = []
    for j, o in enumerate(outcomes):
        row = None
        if len(outcomes) > 1:
            row = {"seed": o.row["seed"], "best": "yes" if j == 0 else "",
                   "all hard rules pass": o.row["all hard rules pass"],
                   "broken hard rules": o.row["broken hard rules"], "quality /100": o.row["quality /100"],
                   "corridor share": o.row["corridor share"]}
        cands.append({"seed": o.seed, "floors": o.floors, "corridor": o.corridor if len(outcomes) > 1 else None,
                      "row": row, "rules": o.rules, "detail": o.detail,
                      "novelty": o.novelty if seed_value is None else None})
    first = outcomes[0]
    shown_seed = first.seed
    if num_floors > 1:
        notes.append(("success", f"Generated {num_floors} floors in {batch.elapsed:.1f}s (seed={shown_seed})."))
        grid0 = first.floors[0]["grid"]
        record_history({
            "seed": shown_seed, "size": f"{num_floors} floors, {len(grid0)}x{len(grid0[0])} tiles each",
            "solvable": all(f["reachable"] for f in first.floors), "satisfaction": None, "repairs": None,
        })
        kind = "multi"
    else:
        if soft_pick and first.soft[1] > 0:
            if first.soft[0] >= first.soft[1]:
                notes.append(("success", f"Auto-retry: all {first.soft[1]} soft quality checks satisfied "
                                         f"(best of {max(batch.tried, 1)} attempt(s))."))
            else:
                notes.append(("info", f"Auto-retry: best result satisfies {first.soft[0]}/{first.soft[1]} soft quality "
                                      f"checks after {max(batch.tried, 1)} attempt(s) (seed={shown_seed})."))
        detail = first.detail
        grid1 = first.floors[0]["grid"]
        record_history({
            "seed": shown_seed, "size": f"{len(grid1)}x{len(grid1[0])} tiles (zoned)",
            "solvable": detail["report"].functional_solvable,
            "satisfaction": detail["report"].constraint_satisfaction_rate,
            "repairs": len(detail["repairs_made"]),
        })
        kind = "single"
    if batch.repeats:
        notes.append(("info", f"{batch.repeats} candidate layout(s) were dropped because they were identical to a "
                              "layout already shown for this request."))
    return {
        "kind": kind, "num_floors": num_floors, "room_counts": room_counts, "second_entrance": second_entrance,
        "auto_repair": req["auto_repair"], "seed": shown_seed, "notes": notes, "cands": cands, "chosen": 0,
        "options_default": bool(job.enforce_l2 and job.auto_repair and job.use_scorer == (scorer is not None)),
        "mode": "exact" if req["zoning"] else "random", "elapsed": batch.elapsed,
    }


def failure_message(batch, fixed_seed, num_floors):
    """A plain explanation of why nothing was returned."""
    if fixed_seed is not None:
        if batch.timed_out:
            return (f"Seed {fixed_seed} did not finish within the {TIME_LIMIT_SECONDS:.0f} s limit, so it was stopped. "
                    "Try another seed.")
        why = f" ({batch.errors[0]})" if batch.errors else ""
        return f"Generation failed for seed {fixed_seed}{why}. Try another seed or different counts."
    if batch.exhausted or (batch.repeats and not batch.errors):
        return (f"No new layout found: {batch.repeats} of {batch.tried} attempts were identical to a layout already "
                "shown for this request, and none is shown again. This request admits only a few different layouts; "
                "change a room count to get new ones.")
    if batch.timed_out:
        return (f"No layout finished within the {TIME_LIMIT_SECONDS:.0f} s limit ({batch.tried} attempt(s)); nothing is "
                "shown rather than a repeat. Try again or change the counts.")
    why = f" ({batch.errors[0]})" if batch.errors else ""
    return f"Generation failed{why}. Try different counts."


# ---------------------------------------------------------------------------------------------------------------
# Drawing a finished result. Images and downloads are cached on (grid, title, theme, scale), so a rerun that
# only changes something else (say the theme of the page chrome) does not redraw every figure.

def _figure(grid, title, theme_name, tile_size_m):
    return render_floor_plan([list(r) for r in grid], tileset, cell_size=1.0, title=title, merge_rooms=True,
                             palette=get_theme(theme_name).figure_palette(), tile_size_m=tile_size_m)


@st.cache_data(show_spinner=False, max_entries=96)
def plan_png(grid, title, theme_name, tile_size_m, thumb):
    fig = _figure(grid, title, theme_name, tile_size_m)
    png = io.BytesIO()
    # a big floor is a big figure: cap the pixel width so drawing a plan never takes seconds
    dpi = min(55 if thumb else 150, (700 if thumb else 2000) / max(fig.get_figwidth(), 1.0))
    fig.savefig(png, format="png", dpi=dpi, bbox_inches="tight", facecolor=fig.get_facecolor())
    plt.close(fig)
    return png.getvalue()


@st.cache_data(show_spinner=False, max_entries=48)
def plan_svg(grid, title, theme_name, tile_size_m):
    fig = _figure(grid, title, theme_name, tile_size_m)
    try:
        return figure_to_svg(fig)
    finally:
        plt.close(fig)


@st.cache_data(show_spinner=False, max_entries=24)
def plan_pdf(grids, titles, theme_name, tile_size_m):
    figs = [_figure(g, t, theme_name, tile_size_m) for g, t in zip(grids, titles)]
    buf = io.BytesIO()
    export_figures_to_pdf(figs, buf)
    for fig in figs:
        plt.close(fig)
    return buf.getvalue()


@st.cache_data(show_spinner=False, max_entries=24)
def plan_json(grids, numbers, request, seed, code, tile_size_m, checks):
    floors = [{"floor_number": n, "grid": [list(r) for r in g]} for n, g in zip(numbers, grids)]
    return to_json_bytes(building_to_dict(floors, tileset, request, seed, code, tile_size_m, checks))


def show_candidates(rows):
    if len(rows) > 1:
        st.caption(f"Best of {len(rows)} candidates, ranked by the independent rule checker:")
        show_table(rows)


def show_compare(res):
    """Side-by-side thumbnails of the candidates of a best-of-N run, each with a button that makes it the one shown."""
    cands = res["cands"]
    if len(cands) < 2:
        return
    st.subheader("Compare candidates")
    numbers = [f["floor_number"] for f in cands[0]["floors"]]
    which = numbers[0]
    if len(numbers) > 1:
        which = st.radio("Floor shown in the thumbnails", numbers, horizontal=True, key="compare_floor",
                         format_func=lambda n: f"Floor {n}")
    scale = tile_m if show_areas else None
    for col, (i, cand) in zip(st.columns(len(cands)), enumerate(cands)):
        with col:
            floor = next(f for f in cand["floors"] if f["floor_number"] == which)
            png = plan_png(_grid_key(floor["grid"]), f"Seed {cand['seed']}", current_theme().name, scale, True)
            st.image(png, width="stretch")
            hard = len(cand["rules"]["hard"])
            corridor = f", corridor {cand['corridor']:.0%}" if cand["corridor"] is not None else ""
            st.caption(f"Seed {cand['seed']}: quality {cand['rules']['quality']:.0f}/100, "
                       f"{hard} hard rule(s) broken{corridor}")
            if i == res["chosen"]:
                st.caption("**Shown below**")
            else:
                st.button("Show this one", key=f"pick{i}", on_click=choose_candidate, args=(i,), width="stretch")


def show_share(res, cand):
    code = share_code_of(res, cand)
    if st.query_params.get("code") != code:
        st.query_params["code"] = code
    st.caption("Share code for this layout (paste it under 'Load a share code' in the sidebar, or send the page "
               "address, which now carries it):")
    st.code(code, language=None)
    if cand.get("novelty") is not None and cand["novelty"] < 1.0:
        st.caption(f"New layout: it differs from the closest layout shown before for this request by "
                   f"{cand['novelty']:.0%} of the plan (never identical to one shown before).")
    if not res["options_default"]:
        st.warning("This plan was made with a non-default option (compatibility, heuristic or repair), so the code "
                   "may not reproduce it exactly: loading a code resets those options to their defaults.")
    return code


def area_text(entry):
    text = f"{entry['label']}: {entry['percent']:.1f}%"
    if show_areas:
        text += f" ({entry['cells'] * tile_m ** 2:.1f} m²)"
    return text


def downloads(res, cand, code, titles):
    """PDF of every floor, SVG of each floor, JSON of the building. The files are built when a button is clicked
    (Streamlit calls the function then), so showing a plan does not wait for them; each is cached."""
    floors = cand["floors"]
    scale = tile_m if show_areas else None
    theme_name = current_theme().name
    grids = tuple(_grid_key(f["grid"]) for f in floors)
    numbers = tuple(f["floor_number"] for f in floors)
    cols = st.columns(2 + len(floors))
    with cols[0]:
        st.download_button("Download all floors as PDF" if len(floors) > 1 else "Download as PDF",
                           data=lambda: plan_pdf(grids, tuple(titles), theme_name, scale),
                           file_name=f"floor_plan_seed{cand['seed']}.pdf", mime="application/pdf", on_click="ignore")
    for col, grid, floor, title in zip(cols[1:], grids, floors, titles):
        with col:
            label = f"Floor {floor['floor_number']} as SVG" if len(floors) > 1 else "Download as SVG"
            st.download_button(label, data=lambda grid=grid, title=title: plan_svg(grid, title, theme_name, scale),
                               file_name=f"floor{floor['floor_number']}_seed{cand['seed']}.svg",
                               mime="image/svg+xml", on_click="ignore")
    request = {"mode": res["mode"], "floors": res["num_floors"], "room_counts": res["room_counts"],
               "second_entrance_near_kitchen": res["second_entrance"]}
    checks = {"hard_rules_broken": len(cand["rules"]["hard"]), "quality_score": round(cand["rules"]["quality"], 1)}
    with cols[-1]:
        st.download_button("Download building as JSON",
                           data=lambda: plan_json(grids, numbers, request, cand["seed"], code, tile_m, checks),
                           file_name=f"building_seed{cand['seed']}.json", mime="application/json", on_click="ignore")


def show_multi(res, cand, code):
    floors = cand["floors"]
    palette_titles = [f"Floor {f['floor_number']}" + (" (Ground)" if f["is_ground"] else "") for f in floors]
    scale = tile_m if show_areas else None
    tabs = st.tabs(palette_titles)
    for tab, floor, title in zip(tabs, floors, palette_titles):
        with tab:
            col1, col2 = st.columns([2, 1])
            with col1:
                png = plan_png(_grid_key(floor["grid"]), title, current_theme().name, scale, False)
                st.image(png, width="stretch")
            with col2:
                st.subheader("Floor Report")
                st.metric("Structural validity", "PASS" if floor["structural_valid"] else "FAIL")
                st.metric("Reachable" + (" (from entrance)" if floor["is_ground"] else " (from staircase)"),
                          "PASS" if floor["reachable"] else "FAIL")
                if not floor["reachable"]:
                    st.warning(f"{floor['unreachable']} cells unreachable on this floor.")
                show_table({rt: floor["room_counts"].get(rt, 0) for rt in ("BED", "BATH", "KIT", "LIV", "STAIR")},
                           index="rooms on this floor")
                if floor["stair_positions"]:
                    st.caption(f"Staircase at macro position(s) {floor['stair_positions']} -- "
                               f"kept identical across all floors.")

                st.divider()
                st.subheader("Area breakdown")
                for entry in compute_area_breakdown(floor["grid"], tileset):
                    st.progress(min(entry["percent"] / 100, 1.0), text=area_text(entry))
    downloads(res, cand, code, palette_titles)


def show_single(res, cand, code):
    best = cand["detail"]
    floor = cand["floors"][0]
    report = best["report"]
    title = f"Generated Floor Plan (seed={cand['seed']})"
    scale = tile_m if show_areas else None
    col1, col2 = st.columns([2, 1])

    with col1:
        png = plan_png(_grid_key(floor["grid"]), title, current_theme().name, scale, False)
        st.image(png, width="stretch")
        downloads(res, cand, code, [title])

    with col2:
        st.subheader("Generation Report")
        st.metric("Seed used", cand["seed"])
        st.metric("Generation time", f"{best['gen_time'] * 1000:.0f} ms")
        if best["exterior_backtracks"] is not None:
            st.metric("Exterior backtracks", best["exterior_backtracks"])

        st.divider()
        st.metric("Zoning attempts needed", best["zoning_attempts"])
        if best["zoning_matched"]:
            st.success("Exact room counts achieved.")
        else:
            st.warning("Could not achieve exact room counts within the attempt budget -- showing closest result.")
        requested_vs_actual = {
            rt: f"{res['room_counts'].get(rt, 0)} requested / {best['actual_counts'].get(rt, 0)} actual"
            for rt in ("BED", "BATH", "KIT", "LIV")
        }
        show_table(requested_vs_actual, index="requested / actual")
        room_connection_results = best["room_connection_results"]
        if room_connection_results:
            fixed_count = sum(1 for r in room_connection_results if r["fixed"])
            total_count = len(room_connection_results)
            if fixed_count == total_count:
                st.success(f"Every room has exactly one connection to a corridor ({fixed_count}/{total_count}).")
            else:
                st.warning(
                    f"{fixed_count}/{total_count} rooms achieved exactly one corridor connection -- "
                    f"the rest needed an extra connection to stay fully reachable (connectivity is "
                    f"prioritized over this rule when the two genuinely conflict)."
                )
            with st.expander("Per-room connection details"):
                show_table([
                    {"room": r["room_type"], "connections": r["connections_after"],
                     "type": r["edge_type"], "connected_to": r["connected_to"],
                     "single_connection_achieved": r["fixed"]}
                    for r in room_connection_results
                ])
        corridor_unified = best["corridor_unified"]
        if corridor_unified is not None:
            if corridor_unified:
                st.success("Corridor network is fully connected (one continuous hallway system).")
            else:
                st.warning("Corridor network has disconnected fragments (rare -- rooms are still all reachable overall).")

        st.divider()
        st.metric("Structural validity", "PASS" if report.structural_valid else "FAIL")
        st.metric("Functional solvability", "PASS" if report.functional_solvable else "FAIL")
        st.metric("Constraint satisfaction", f"{report.constraint_satisfaction_rate:.0%}")
        st.metric("Entrance cells found", len(report.entrance_cells))
        if best["entrance_conversions"]:
            st.caption(f"Capped to a single entrance ({best['entrance_conversions']} surplus cell(s) converted to ordinary rooms).")

        st.divider()
        st.subheader("Area breakdown")
        for entry in compute_area_breakdown(floor["grid"], tileset):
            st.progress(min(entry["percent"] / 100, 1.0), text=area_text(entry))

        if res["auto_repair"]:
            repairs_made = best["repairs_made"]
            st.divider()
            st.metric("Repairs applied", len(repairs_made))
            if not report.functional_solvable:
                st.warning(
                    f"{len(report.unreachable_cells)} cells still unreachable after repair -- "
                    "this happens in a small fraction of cases where no valid door "
                    "substitution exists anywhere along the disconnected boundary."
                )
            elif repairs_made:
                st.success(f"Fully connected after {len(repairs_made)} repair(s).")


def show_result(res):
    if "error" in res:
        st.error(res["error"])
        return
    for kind, text in res["notes"]:
        getattr(st, kind)(text)
    cand = res["cands"][res["chosen"]]
    show_candidates([c["row"] for c in res["cands"]] if res["cands"][0]["row"] else [])
    show_compare(res)
    show_rule_check(cand["rules"])
    code = show_share(res, cand)
    (show_multi if res["kind"] == "multi" else show_single)(res, cand, code)


if generate_clicked or st.session_state.pop("autogen", False):
    st.session_state.pop("compare_floor", None)   # a new result may have a different number of floors
    request = {"zoning": zoning_enabled, "floors": num_floors, "counts": dict(room_counts),
               "second": second_entrance_near_kitchen, "auto_retry": auto_retry_quality, "best_of": best_of,
               "enforce_l2": enforce_layer2, "use_scorer": bool(use_scorer), "auto_repair": auto_repair,
               "seed": seed_value}
    try:
        with st.spinner(f"Generating (always within {TIME_LIMIT_SECONDS:.0f} s)..."):
            st.session_state["result"] = run_generation(request)
    except GenerationFailed as exc:
        st.session_state["result"] = {"error": str(exc)}

if st.session_state.get("result"):
    show_result(st.session_state["result"])
else:
    st.info("Configure settings in the sidebar and click **Generate Floor Plan** to begin.")

show_history()
