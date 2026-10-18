"""Watch the generator work: frame-by-frame traces of WFC and N-WFC and an
animated-GIF renderer.

    frames = trace_wfc(tileset, 13, 13, seed=1)           # cell by cell
    frames = trace_nwfc(tileset, 4, 4, 4, seed=1)         # subgrid by subgrid
    render_gif(frames, "wfc.gif")

A frame shows what is decided so far (room types), how undecided the rest is
(entropy = number of candidate tiles left per cell), the cell or subgrid just
touched, and a label. Contradictions and N-WFC backtracks get their own frames
so a failed attempt is visible rather than silently replaced.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from nwfc import NWFCError, solve_nwfc
from visualize import ROOM_COLORS
from wfc_core import Contradiction, WFCGrid

Cell = Tuple[int, int]


@dataclass
class Frame:
    room_types: List[List[Optional[str]]]   # None = not decided yet
    entropy: List[List[int]]                # candidate tiles left (1 = decided, 0 = unknown/not applicable)
    focus: Optional[Tuple[Cell, Cell]]      # (top-left, bottom-right) cell box just touched
    label: str
    kind: str = "step"                      # "step", "contradiction", "backtrack", "final"


def _types_and_entropy(grid: WFCGrid):
    types, entropy = [], []
    for r in range(grid.rows):
        trow, erow = [], []
        for c in range(grid.cols):
            cands = grid.cells[r][c]
            erow.append(len(cands))
            trow.append(grid.tileset.tiles[next(iter(cands))].room_type if len(cands) == 1 else None)
        types.append(trow)
        entropy.append(erow)
    return types, entropy


def trace_wfc(tileset, rows: int, cols: int, seed: int = 0, enforce_layer2: bool = False,
              max_restarts: int = 20, max_frames: int = 300) -> List[Frame]:
    """Baseline WFC, one frame per collapse (thinned to about `max_frames`),
    plus a frame for every contradiction (after which the grid restarts)."""
    random.seed(seed)
    grid = WFCGrid(rows=rows, cols=cols, tileset=tileset, enforce_layer2=enforce_layer2)
    every = max(1, math.ceil(rows * cols / max_frames))
    frames: List[Frame] = []
    for attempt in range(max_restarts):
        step = 0
        try:
            while True:
                cell = grid.entropy_cell()
                if cell is None:
                    break
                r, c = cell
                grid.collapse(r, c)
                grid.propagate(r, c)
                step += 1
                if step % every == 0:
                    types, entropy = _types_and_entropy(grid)
                    frames.append(Frame(types, entropy, ((r, c), (r, c)), f"attempt {attempt + 1}: collapse {step}"))
            types, entropy = _types_and_entropy(grid)
            frames.append(Frame(types, entropy, None, f"done after {attempt} restart(s)", "final"))
            return frames
        except Contradiction as exc:
            types, entropy = _types_and_entropy(grid)
            box = (exc.cell, exc.cell) if exc.cell else None
            frames.append(Frame(types, entropy, box, f"contradiction at {exc.cell} ({exc.cause}): restart", "contradiction"))
            grid.reset()
    return frames


def trace_nwfc(tileset, A: int, B: int, C: int, seed: int = 0, enforce_layer2: bool = False,
               max_exterior_backtracks: int = 200, room_plan=None) -> List[Frame]:
    """N-WFC, one frame per solved subgrid and one per exterior backtrack. If
    the run fails, the last frame says so."""
    random.seed(seed)
    step = C - 1
    rows, cols = A * step + 1, B * step + 1
    frames: List[Frame] = []

    def snapshot(subgrids):
        types = [[None] * cols for _ in range(rows)]
        entropy = [[0] * cols for _ in range(rows)]
        for (a, b), tile_grid in subgrids.items():
            for r in range(C):
                for c in range(C):
                    types[a * step + r][b * step + c] = tileset.tiles[tile_grid[r][c]].room_type
                    entropy[a * step + r][b * step + c] = 1
        return types, entropy

    def box(a, b):
        return ((a * step, b * step), (a * step + step, b * step + step))

    def on_progress(kind, subgrid, subgrids):
        types, entropy = snapshot(subgrids)
        if kind == "solved":
            frames.append(Frame(types, entropy, box(*subgrid), f"subgrid {subgrid} solved ({len(subgrids)}/{A * B})"))
        else:
            frames.append(Frame(types, entropy, box(*subgrid), f"conflict at {subgrid}: redoing earlier subgrids", "backtrack"))

    try:
        result = solve_nwfc(tileset, A, B, C, enforce_layer2=enforce_layer2, room_plan=room_plan,
                            max_exterior_backtracks=max_exterior_backtracks, progress=on_progress)
        types, entropy = snapshot(result.subgrids)
        frames.append(Frame(types, entropy, None,
                            f"done: {result.exterior_backtracks} exterior backtrack(s)", "final"))
    except NWFCError as exc:
        types = frames[-1].room_types if frames else [[None] * cols for _ in range(rows)]
        entropy = frames[-1].entropy if frames else [[0] * cols for _ in range(rows)]
        frames.append(Frame(types, entropy, None, f"FAILED at subgrid {exc.at} after {exc.exterior_backtracks} backtracks",
                            "contradiction"))
    return frames


def render_frame(frame: Frame, axes) -> None:
    """Draw one frame onto two matplotlib axes: decided room types, entropy."""
    import numpy as np

    rows, cols = len(frame.room_types), len(frame.room_types[0])
    image = np.ones((rows, cols, 3))
    undecided = (0.80, 0.80, 0.80)
    for r in range(rows):
        for c in range(cols):
            t = frame.room_types[r][c]
            image[r, c] = _rgb(ROOM_COLORS.get(t, "#999999")) if t else undecided
    ax_types, ax_entropy = axes
    ax_types.clear()
    ax_types.imshow(image, interpolation="nearest")
    ax_types.set_title(frame.label, fontsize=9, color="#B71C1C" if frame.kind in ("contradiction", "backtrack") else "black")
    ent = np.array(frame.entropy, dtype=float)
    shade = np.where(ent > 0, np.log2(np.maximum(ent, 1)), np.nan)
    ax_entropy.clear()
    ax_entropy.imshow(shade, cmap="viridis", interpolation="nearest", vmin=0, vmax=max(1.0, np.nanmax(shade) if np.isfinite(shade).any() else 1.0))
    ax_entropy.set_title("undecided (bright) to decided (dark)", fontsize=9)
    if frame.focus:
        (r0, c0), (r1, c1) = frame.focus
        colour = "#B71C1C" if frame.kind in ("contradiction", "backtrack") else "#1565C0"
        for ax in (ax_types, ax_entropy):
            ax.add_patch(__import__("matplotlib.patches", fromlist=["Rectangle"]).Rectangle(
                (c0 - 0.5, r0 - 0.5), c1 - c0 + 1, r1 - r0 + 1, fill=False, edgecolor=colour, linewidth=2))
    for ax in axes:
        ax.set_xticks([])
        ax.set_yticks([])


def _rgb(hex_colour: str):
    h = hex_colour.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def render_gif(frames: Sequence[Frame], path: str, fps: int = 6, hold_last: int = 12, dpi: int = 70) -> None:
    """Write the frames as an animated GIF (the last frame is held)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import PillowWriter

    fig, axes = plt.subplots(1, 2, figsize=(8, 4.4))
    writer = PillowWriter(fps=fps)
    with writer.saving(fig, path, dpi):
        for frame in frames:
            render_frame(frame, axes)
            writer.grab_frame()
        for _ in range(hold_last):
            writer.grab_frame()
    plt.close(fig)
