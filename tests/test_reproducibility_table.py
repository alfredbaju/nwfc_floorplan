"""The reproducibility table lists every building figure of the report appendix and the paper."""

import os
import re
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "experiments"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from reproducibility_table import FIGURES

ROOT = os.path.join(os.path.dirname(__file__), "..")


def _seeds_in(path, pattern):
    full = os.path.join(ROOT, path)
    if not os.path.exists(full):
        # The report and the paper are project documents kept on the author's machine, not in the repository.
        pytest.skip(f"{path} is not in this checkout")
    with open(full, encoding="utf-8") as fh:
        return set(map(int, re.findall(pattern, fh.read())))


def test_every_appendix_and_paper_building_figure_is_in_the_table():
    listed = {f[0] for f in FIGURES}
    appendix = _seeds_in("report/Appendix.tex", r"\\(?:onefig|twofig|threefigL?)\{(\d+)\}")
    paper = _seeds_in("paper/paper.tex", r"figs/p(\d+)-\d\.png")
    assert appendix and paper
    assert appendix <= listed and paper <= listed, (appendix | paper) - listed


def test_every_row_is_a_supported_request():
    from suggest import refusal_reason
    for seed, floors, req, _, _ in FIGURES:
        assert refusal_reason(floors, req) is None, seed
