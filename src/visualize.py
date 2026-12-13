"""Render a generated tile-id grid as an actual floor-plan diagram using
matplotlib: colored rooms, walls as solid black lines, doors as gapped
brown openings, corridors/open archways as lighter dashed lines.

This turns wfc_core.py / nwfc.py output (a 2-D grid of tile ids) into
something a person can actually look at and evaluate, rather than raw
room-type text -- the E4 qualitative case studies in your experiment plan
depend on this.
"""

import os
import sys

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

sys.path.insert(0, os.path.dirname(__file__))

ROOM_COLORS = {
    "BED": "#F6C6C6",
    "BATH": "#AEDFF7",
    "KIT": "#FDE7A8",
    "LIV": "#C9E4CA",
    "COR": "#E3E3E3",
    "ENT": "#FFC98B",
    "EXT": "#FFFFFF",
    "STAIR": "#D5B8E0",
    "BALC": "#BFE3D0",
}
ROOM_LABELS = {
    "BED": "Bedroom",
    "BATH": "Bathroom",
    "KIT": "Kitchen",
    "LIV": "Living",
    "COR": "Corridor",
    "ENT": "Entrance",
    "EXT": "Exterior",
    "STAIR": "Staircase",
    "BALC": "Balcony",
}

WALL_STYLE = dict(color="black", linewidth=3, solid_capstyle="round")
DOOR_STYLE = dict(color="#8B5A2B", linewidth=3)
OPEN_STYLE = dict(color="#999999", linewidth=1, linestyle=(0, (1, 2)))
CORRIDOR_STYLE = dict(color="#999999", linewidth=1.5, linestyle=(0, (4, 2)))

EDGE_STYLES = {"W": WALL_STYLE, "D": DOOR_STYLE, "O": OPEN_STYLE, "C": CORRIDOR_STYLE}
DOOR_GAP_EDGES = {"D"}  # edge types drawn with a visible gap (an opening), not a solid line


def _ui_scale(fig_width_inches):
    """How much to enlarge fonts and lines so a themed plan stays readable when the app shrinks a wide figure
    to the page width (a 34-tile floor is about 30 inches wide, shown about 7 inches wide)."""
    return max(1.0, fig_width_inches / 7.5)


def _styles_for(palette, scale=1.0):
    """Edge styles for a theme palette (``themes.Theme.figure_palette()``); the module defaults if None."""
    if not palette:
        return EDGE_STYLES, WALL_STYLE, DOOR_STYLE
    wall = dict(WALL_STYLE, color=palette["wall"], linewidth=WALL_STYLE["linewidth"] * scale * 0.7)
    door = dict(DOOR_STYLE, color=palette["door"], linewidth=DOOR_STYLE["linewidth"] * scale * 0.7)
    soft = palette["soft_line"]
    edges = {"W": wall, "D": door,
             "O": dict(OPEN_STYLE, color=soft, linewidth=OPEN_STYLE["linewidth"] * scale * 0.7),
             "C": dict(CORRIDOR_STYLE, color=soft, linewidth=CORRIDOR_STYLE["linewidth"] * scale * 0.7)}
    return edges, wall, door


def _draw_edge(ax, edge_type, p1, p2, cell_size, styles=None):
    edge_styles, wall_style, door_style = styles or (EDGE_STYLES, WALL_STYLE, DOOR_STYLE)
    style = edge_styles.get(edge_type, dict(color="lightgray", linewidth=0.5))
    if edge_type in DOOR_GAP_EDGES:
        # Draw two short wall stubs (the wall the door is set into) with
        # a visibly colored door-style bar filling the gap between them
        # -- previously the gap was left with only plain wall-colored
        # stubs, so a door was indistinguishable from a broken wall.
        gap = cell_size * 0.35
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = (x2 - x1), (y2 - y1)
        length = (dx**2 + dy**2) ** 0.5
        ux, uy = dx / length, dy / length
        stub_len = (length - gap) / 2
        gap_start = (x1 + ux * stub_len, y1 + uy * stub_len)
        gap_end = (x2 - ux * stub_len, y2 - uy * stub_len)
        ax.plot([x1, gap_start[0]], [y1, gap_start[1]], **wall_style)
        ax.plot([gap_end[0], x2], [gap_end[1], y2], **wall_style)
        ax.plot([gap_start[0], gap_end[0]], [gap_start[1], gap_end[1]], **door_style, solid_capstyle="butt")
    else:
        ax.plot([p1[0], p2[0]], [p1[1], p2[1]], **style)


def _find_room_components(tile_id_grid, tileset):
    """Group cells into connected 'room instances': contiguous cells
    sharing the same room_type, connected via any traversable edge (O, D,
    or C -- treated loosely here since this is a rendering concern, not a
    Layer 1/2 generation concern). Returns a dict (r,c) -> component_id
    and a dict component_id -> list of (r,c).
    """
    rows = len(tile_id_grid)
    cols = len(tile_id_grid[0])
    cell_to_component = {}
    components = {}
    next_id = 0

    for r in range(rows):
        for c in range(cols):
            if (r, c) in cell_to_component:
                continue
            room_type = tileset.tiles[tile_id_grid[r][c]].room_type
            # BFS over same-room_type neighbors
            stack = [(r, c)]
            cell_to_component[(r, c)] = next_id
            members = [(r, c)]
            while stack:
                cr, cc = stack.pop()
                for dr, dc in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nr, nc = cr + dr, cc + dc
                    if not (0 <= nr < rows and 0 <= nc < cols):
                        continue
                    if (nr, nc) in cell_to_component:
                        continue
                    if tileset.tiles[tile_id_grid[nr][nc]].room_type != room_type:
                        continue
                    cell_to_component[(nr, nc)] = next_id
                    members.append((nr, nc))
                    stack.append((nr, nc))
            components[next_id] = members
            next_id += 1

    return cell_to_component, components


SCHEMATIC_NOTICE = "Schematic concept layout only - not building-code compliant."


def _label_cell(members):
    """The cell where a room's label goes: always a cell of the room itself. The centroid of an L- or U-shaped room
    (a bent corridor, say) can fall inside a neighbouring room, so the label goes to the thickest part of the room
    instead (most cells away from the room's edge), the one nearest the centroid among equals."""
    cells = set(members)
    depth = {}
    frontier = []
    for r, c in cells:
        if any(n not in cells for n in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1))):
            depth[(r, c)] = 1
            frontier.append((r, c))
    while frontier:
        nxt = []
        for r, c in frontier:
            for n in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if n in cells and n not in depth:
                    depth[n] = depth[(r, c)] + 1
                    nxt.append(n)
        frontier = nxt
    mr = sum(r for r, _ in cells) / len(cells)
    mc = sum(c for _, c in cells) / len(cells)
    return max(cells, key=lambda p: (depth[p], -((p[0] - mr) ** 2 + (p[1] - mc) ** 2)))


def render_floor_plan(tile_id_grid, tileset, cell_size=1.0, title=None,
                       show_labels=True, save_path=None, merge_rooms=True, palette=None, tile_size_m=None):
    """Render a tile-id grid as a floor-plan diagram.

    tile_id_grid: 2-D list of tile ids (as produced by wfc_core.solve or
        nwfc.solve_nwfc's .global_grid).
    tileset: the Tileset instance used to generate the grid.
    merge_rooms: if True (default), adjacent cells of the same room_type
        are rendered as one continuous shape (no internal grid lines,
        one label at the centroid) instead of a visible per-cell grid --
        this is what makes the output read as an actual floor plan rather
        than a lattice of 1x1 rooms.
    save_path: if given, writes a PNG there. Either way, returns the
        matplotlib Figure so it can also be displayed inline.
    palette: optional colour set from ``themes.Theme.figure_palette()`` (room fills, walls, doors, background,
        text). None keeps the original light colours, which the report, API and experiments rely on.
    tile_size_m: if given (metres per tile side), each room's label also shows its approximate area in m2
        (cells x tile_size_m squared). Schematic: tiles are not a surveyed unit.
    """
    room_colors = palette["rooms"] if palette else ROOM_COLORS
    text_colour = palette["text"] if palette else "#333333"
    star_colour = palette["entrance_star"] if palette else "#B8860B"
    rows = len(tile_id_grid)
    cols = len(tile_id_grid[0])
    fig_w = max(4, cols * cell_size * 0.9)
    scale = _ui_scale(fig_w) if palette else 1.0   # themed (on-screen) figures only; report/API figures unchanged
    styles = _styles_for(palette, scale)

    cell_to_component, components = _find_room_components(tile_id_grid, tileset) if merge_rooms else ({}, {})

    fig, ax = plt.subplots(figsize=(fig_w, max(4, rows * cell_size * 0.9)))
    if palette:
        fig.patch.set_facecolor(palette["plot_bg"])
        ax.set_facecolor(palette["plot_bg"])

    for r in range(rows):
        for c in range(cols):
            tile = tileset.tiles[tile_id_grid[r][c]]
            x = c * cell_size
            y = (rows - 1 - r) * cell_size  # flip so row 0 renders at the top
            color = room_colors.get(tile.room_type, "#DDDDDD")
            ax.add_patch(mpatches.Rectangle((x, y), cell_size, cell_size,
                                             facecolor=color, edgecolor="none"))

    if show_labels:
        if merge_rooms:
            for comp_id, members in components.items():
                room_type = tileset.tiles[tile_id_grid[members[0][0]][members[0][1]]].room_type
                if room_type == "EXT":
                    continue
                ar, ac = _label_cell(members)
                cy = (rows - 1 - ar + 0.5) * cell_size
                cx = (ac + 0.5) * cell_size
                if room_type == "ENT":
                    ax.plot(cx, cy, marker="*", color=star_colour, markersize=16 * scale, zorder=5)
                else:
                    label_colour = palette["label_on"].get(room_type, text_colour) if palette else text_colour
                    label = ROOM_LABELS.get(room_type, room_type)
                    if tile_size_m:
                        label += f"\n{len(members) * tile_size_m ** 2:.1f} m\u00b2"
                    ax.text(cx, cy, label, ha="center", va="center", fontsize=9 * scale, color=label_colour,
                            weight="medium", linespacing=1.3)
        else:
            for r in range(rows):
                for c in range(cols):
                    tile = tileset.tiles[tile_id_grid[r][c]]
                    x = c * cell_size
                    y = (rows - 1 - r) * cell_size
                    if tile.room_type == "ENT":
                        ax.plot(x + cell_size / 2, y + cell_size / 2, marker="*",
                                color=star_colour, markersize=14 * scale, zorder=5)
                    elif tile.room_type != "EXT" and cell_size >= 0.5:
                        ax.text(x + cell_size / 2, y + cell_size / 2, tile.room_type,
                                ha="center", va="center", fontsize=7, color=text_colour)

    for r in range(rows):
        for c in range(cols):
            tile = tileset.tiles[tile_id_grid[r][c]]
            x = c * cell_size
            y = (rows - 1 - r) * cell_size

            def maybe_draw(edge_type, p1, p2, nr, nc):
                if merge_rooms and 0 <= nr < rows and 0 <= nc < cols:
                    if cell_to_component.get((r, c)) == cell_to_component.get((nr, nc)):
                        return  # same room instance -- no internal line
                _draw_edge(ax, edge_type, p1, p2, cell_size, styles)

            maybe_draw(tile.e_n, (x, y + cell_size), (x + cell_size, y + cell_size), r - 1, c)
            maybe_draw(tile.e_s, (x, y), (x + cell_size, y), r + 1, c)
            maybe_draw(tile.e_w, (x, y), (x, y + cell_size), r, c - 1)
            maybe_draw(tile.e_e, (x + cell_size, y), (x + cell_size, y + cell_size), r, c + 1)

    ax.set_xlim(0, cols * cell_size)
    ax.set_ylim(0, rows * cell_size)
    ax.set_aspect("equal")
    ax.axis("off")
    if title:
        ax.set_title(title, fontsize=12 * scale, **({"color": palette["text"]} if palette else {}))

    used_types = {tileset.tiles[tid].room_type for row in tile_id_grid for tid in row}
    legend_handles = [
        mpatches.Patch(facecolor=room_colors.get(rt, "#DDDDDD"),
                       edgecolor=palette["muted"] if palette else "black", linewidth=0.5,
                        label=ROOM_LABELS.get(rt, rt))
        for rt in sorted(used_types)
    ]
    legend_handles.append(plt.Line2D([0], [0], color=styles[1]["color"], lw=3 * scale, label="Wall"))
    legend_handles.append(plt.Line2D([0], [0], color=styles[2]["color"], lw=3 * scale, label="Door"))
    legend = ax.legend(handles=legend_handles, loc="upper left", bbox_to_anchor=(1.02, 1),
                       fontsize=8 * scale, frameon=False)
    if palette:
        for text in legend.get_texts():
            text.set_color(palette["text"])

    plt.tight_layout()
    fig.text(0.5, 0.0, SCHEMATIC_NOTICE, ha="center", va="top", fontsize=7 * scale,
             color=palette["muted"] if palette else "dimgray", style="italic")
    if save_path:
        fig.savefig(save_path, dpi=150, bbox_inches="tight", facecolor=fig.get_facecolor())
    return fig


def compute_area_breakdown(tile_id_grid, tileset, exclude_types=("EXT",)):
    """Compute each room type's share of the total floor area, as a
    percentage of all non-excluded cells (EXT/void cells are excluded by
    default, since they aren't real floor area). Returns a list of
    {"room_type", "label", "cells", "percent"} dicts, sorted by area
    descending, largest room type first.
    """
    rows = len(tile_id_grid)
    cols = len(tile_id_grid[0]) if rows else 0
    counts = {}
    total = 0
    for r in range(rows):
        for c in range(cols):
            room_type = tileset.tiles[tile_id_grid[r][c]].room_type
            if room_type in exclude_types:
                continue
            counts[room_type] = counts.get(room_type, 0) + 1
            total += 1

    breakdown = []
    for room_type, cells in counts.items():
        breakdown.append({
            "room_type": room_type,
            "label": ROOM_LABELS.get(room_type, room_type),
            "cells": cells,
            "percent": (cells / total * 100) if total else 0.0,
        })
    breakdown.sort(key=lambda d: d["percent"], reverse=True)
    return breakdown


def export_figures_to_pdf(figures, destination):
    """Combine several matplotlib Figures into a single multi-page PDF,
    one figure per page, in the given order. Used to bundle all floors
    of a generated building into one downloadable document rather than
    a separate image per floor.

    figures: list of matplotlib Figure objects (as returned by
    render_floor_plan). destination: a file path (str) to write the PDF
    to, or a file-like object (e.g. io.BytesIO) to write into -- the
    latter is used to build the PDF entirely in memory for a Streamlit
    download button, without touching disk.
    """
    from matplotlib.backends.backend_pdf import PdfPages

    with PdfPages(destination) as pdf:
        for fig in figures:
            pdf.savefig(fig, bbox_inches="tight")
    return destination


if __name__ == "__main__":
    import random
    from tileset import Tileset
    from nwfc import solve_nwfc

    DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "tileset_core.json")
    tileset = Tileset.load(DATA_PATH)

    random.seed(1)
    result = solve_nwfc(tileset, A=3, B=3, C=4)

    out_dir = os.path.join(os.path.dirname(__file__), "..", "data", "generated")
    os.makedirs(out_dir, exist_ok=True)

    render_floor_plan(result.global_grid, tileset, cell_size=1.0,
                       title="N-WFC generated floor plan -- unmerged (before)",
                       merge_rooms=False,
                       save_path=os.path.join(out_dir, "demo_floorplan_before.png"))
    render_floor_plan(result.global_grid, tileset, cell_size=1.0,
                       title="N-WFC generated floor plan -- merged rooms (after)",
                       merge_rooms=True,
                       save_path=os.path.join(out_dir, "demo_floorplan_after.png"))
    print(f"Saved to {out_dir}")