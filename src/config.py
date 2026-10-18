"""Generation settings as one validated object, loadable from JSON.

The tuning knobs of the planner live as constants in zoning.py. This module
is the supported way to read and change them:

    from config import GenerationConfig, apply_config, current_config, setup_logging

    cfg = GenerationConfig.load("configs/default.json")
    cfg.corridor_accept_share = 0.20     # stricter corridor cap
    apply_config(cfg)

    setup_logging("INFO")                # see grid choices and fail-soft warnings

Changing a setting that affects which grid is chosen (the corridor cap, trim
target, shortlist size) changes the grid-cache key, so stale choices are not
reused.
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, fields
from typing import Optional

import zoning

# GenerationConfig field -> zoning module constant
_MAPPING = {
    "corridor_accept_share": "CORRIDOR_ACCEPT_SHARE",
    "corridor_trim_target": "CORRIDOR_TRIM_TARGET",
    "trim_shortlist": "TRIM_SHORTLIST",
    "kitchen_to_living_max": "KITCHEN_TO_LIVING_MAX",
    "kitchen_to_living_stretch": "KITCHEN_TO_LIVING_STRETCH",
    "enforce_layout_rules": "ENFORCE_LAYOUT_RULES",
    "forbid_living_balcony_contact": "FORBID_LIV_BALC_CONTACT",
    "per_attempt_time_cap": "PER_ATTEMPT_TIME_CAP",
    "grid_search_time_budget": "GRID_SEARCH_TIME_BUDGET",
}


@dataclass
class GenerationConfig:
    corridor_accept_share: float = 0.239   # max corridor share of a floor's tile grid (the 24% cap)
    corridor_trim_target: float = 0.18     # spare corridor is handed to rooms until it is this low
    trim_shortlist: int = 12               # best-scoring plans that are trimmed; least corridor wins
    kitchen_to_living_max: float = 0.9     # kitchen may grow to this multiple of the living room...
    kitchen_to_living_stretch: float = 2.0 # ...or this, only when the corridor is still over target
    enforce_layout_rules: bool = True      # False: skip grid growth and acceptance checks (experiments)
    forbid_living_balcony_contact: bool = True
    per_attempt_time_cap: float = 4.0      # seconds per tile-solve attempt
    grid_search_time_budget: float = 600.0 # safety cap (seconds) on the one-off grid search

    def validate(self) -> "GenerationConfig":
        if not 0.05 <= self.corridor_accept_share <= 0.6:
            raise ValueError("corridor_accept_share must be between 0.05 and 0.6")
        if not 0.0 <= self.corridor_trim_target <= self.corridor_accept_share:
            raise ValueError("corridor_trim_target must be between 0 and corridor_accept_share")
        if self.trim_shortlist < 1:
            raise ValueError("trim_shortlist must be at least 1")
        if not 0.2 <= self.kitchen_to_living_max <= self.kitchen_to_living_stretch:
            raise ValueError("kitchen_to_living_max must be >= 0.2 and <= kitchen_to_living_stretch")
        if self.per_attempt_time_cap <= 0 or self.grid_search_time_budget <= 0:
            raise ValueError("time limits must be positive")
        return self

    @classmethod
    def from_dict(cls, data: dict) -> "GenerationConfig":
        known = {f.name for f in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"unknown setting(s): {sorted(unknown)}; known: {sorted(known)}")
        return cls(**data).validate()

    @classmethod
    def load(cls, path: str) -> "GenerationConfig":
        with open(path, encoding="utf-8") as fh:
            return cls.from_dict(json.load(fh))

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(asdict(self), fh, indent=2)
            fh.write("\n")


def current_config() -> GenerationConfig:
    """The settings the generator is using right now."""
    return GenerationConfig(**{name: getattr(zoning, const) for name, const in _MAPPING.items()})


def apply_config(config: GenerationConfig) -> None:
    """Make the generator use these settings (validated first)."""
    config.validate()
    for name, const in _MAPPING.items():
        setattr(zoning, const, getattr(config, name))


def setup_logging(level: str = "INFO", stream=None) -> None:
    """Show the generator's log messages (a convenience for scripts; the
    library itself never configures logging)."""
    handler = logging.StreamHandler(stream)
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s", "%H:%M:%S"))
    root = logging.getLogger("nwfc")
    root.handlers[:] = [handler]
    root.setLevel(getattr(logging, level.upper()))
    root.propagate = False
