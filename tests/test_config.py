"""Settings object, JSON round trip, and that applying it changes the generator."""
import io
import json
import logging

import pytest

import zoning
from config import GenerationConfig, apply_config, current_config, setup_logging


@pytest.fixture(autouse=True)
def restore_settings():
    before = current_config()
    yield
    apply_config(before)


def test_default_file_matches_the_built_in_defaults():
    assert GenerationConfig.load("configs/default.json") == GenerationConfig()


def test_apply_changes_the_generator_and_current_reads_it_back():
    cfg = GenerationConfig(corridor_accept_share=0.20, corridor_trim_target=0.15, trim_shortlist=3)
    apply_config(cfg)
    assert zoning.CORRIDOR_ACCEPT_SHARE == 0.20 and zoning.TRIM_SHORTLIST == 3
    assert current_config() == cfg


def test_json_round_trip(tmp_path):
    path = tmp_path / "c.json"
    cfg = GenerationConfig(corridor_accept_share=0.22, enforce_layout_rules=False)
    cfg.save(str(path))
    assert GenerationConfig.load(str(path)) == cfg
    assert json.loads(path.read_text())["corridor_accept_share"] == 0.22


@pytest.mark.parametrize("bad", [
    {"corridor_accept_share": 0.9},
    {"corridor_accept_share": 0.2, "corridor_trim_target": 0.3},
    {"trim_shortlist": 0},
    {"per_attempt_time_cap": 0},
    {"kitchen_to_living_max": 3.0},
    {"no_such_setting": 1},
])
def test_invalid_settings_are_rejected(bad):
    with pytest.raises(ValueError):
        GenerationConfig.from_dict(bad)


def test_grid_cache_key_depends_on_the_settings():
    counts = [{"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}]
    before = zoning._grid_cache_key(counts)
    apply_config(GenerationConfig(corridor_accept_share=0.20, corridor_trim_target=0.15))
    assert zoning._grid_cache_key(counts) != before


def test_logging_reports_the_grid_choice(tmp_path, monkeypatch):
    monkeypatch.setattr(zoning, "_GRID_CACHE_FILE", str(tmp_path / "cache.json"))
    monkeypatch.setenv("NWFC_NO_PREBUILT", "1")   # the log line comes from a real search
    zoning._GRID_CHOICE_CACHE.clear()
    stream = io.StringIO()
    setup_logging("INFO", stream)
    try:
        zoning.choose_shared_grid([{"BED": 2, "BATH": 1, "KIT": 1, "LIV": 1}], workers=1)
    finally:
        logging.getLogger("nwfc").handlers.clear()
        zoning._GRID_CHOICE_CACHE.clear()
    assert "grid" in stream.getvalue() and "chosen" in stream.getvalue()
