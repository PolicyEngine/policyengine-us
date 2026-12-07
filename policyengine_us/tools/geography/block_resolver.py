"""Thin PolicyEngine-US adapter over ``microcosm-geo``'s 2020 Census block spine.

All spine loading, set-intersection constraint resolution, conflict validation,
and vectorized block lookup live in the engine-agnostic ``microcosm-geo``
package so ``policyengine-us``, ``policyengine.py``, the Household API, and
future Axiom share the exact same geography spine with zero duplication.

This module provides:
- County enum <-> 5-digit FIPS bridging for ``policyengine-us``'s ``County`` enum,
- ``resolve_situation_geography`` (entity-based ``preprocess_situation`` hook), and
- ``resolve_simulation_geography`` / ``install_geography_spine_sync`` (flat YAML
  ``build_from_variables`` bridge).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
from microcosm.geo.countries.us import (
    COUNTY_FLAG_CONDITIONS,
    OUTLYING_TERRITORY_COUNTY_FIPS,
    OUTLYING_TERRITORY_STATE_FIPS,
    PLACE_FLAG_CONDITIONS,
    STATE_CODE_TO_FIPS,
    STATE_FIPS_TO_CODE,
    STATE_FLAG_CONDITIONS,
    US_CONSTRAINT_VARIABLES,
    US_DERIVED_VARIABLES,
    USBlockAttributes,
    USGeographyResolver,
    load_us_spine,
)
from microcosm.geo.spine import GeographyConflictError

from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
)

GEOGRAPHY_CONSTRAINT_VARIABLES = US_CONSTRAINT_VARIABLES
REDUNDANT_DERIVED_GEOGRAPHY_INPUTS = US_DERIVED_VARIABLES - {"county_fips"}
BlockAttributes = USBlockAttributes


@dataclass(frozen=True)
class ResolvedGeography:
    """Single-household resolution output."""

    block_geoid: str
    state_fips: int | None = None
    county_fips: str = ""
    is_outlying_territory: bool = False


@lru_cache(maxsize=1)
def _county_lookup_tables() -> tuple[dict[str, str], dict[str, str], dict[int, str]]:
    """Build County enum member name / display value / index -> 5-digit county_fips."""
    from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
        County,
    )

    df = load_county_fips_dataset()
    enum_indices = map_county_string_to_enum(df["county_name"], df["state"])
    name_to_fips: dict[str, str] = {}
    value_to_fips: dict[str, str] = {}
    idx_to_fips: dict[int, str] = {}
    for idx_val, fips_str in zip(
        enum_indices.tolist(), df["county_fips"].astype(str).str.zfill(5).tolist()
    ):
        if idx_val == 0:
            continue  # UNKNOWN
        member_name = County._member_names_[idx_val]
        member = County[member_name]
        name_to_fips.setdefault(member_name, fips_str)
        value_to_fips.setdefault(member.value.upper(), fips_str)
        idx_to_fips.setdefault(idx_val, fips_str)
    return name_to_fips, value_to_fips, idx_to_fips


def _resolve_pe_county(var_name: str, raw: Any) -> str | None:
    """Map PolicyEngine-US ``county`` / ``county_str`` inputs to 5-digit county_fips."""
    name_to_fips, value_to_fips, idx_to_fips = _county_lookup_tables()
    if isinstance(raw, (int, np.integer)) and not isinstance(raw, bool):
        if int(raw) == 0:
            return None  # County.UNKNOWN sentinel treated as unconstrained
        fips = idx_to_fips.get(int(raw))
        if fips is None:
            raise GeographyConflictError(f"Unknown {var_name}={raw!r}.")
        return fips
    if hasattr(raw, "name"):
        text = str(raw.name).strip()
    elif isinstance(raw, bytes):
        text = raw.decode("utf-8").strip()
    else:
        text = str(raw).strip()
    if not text or text.upper() == "UNKNOWN":
        return None
    upper = text.upper()
    fips = name_to_fips.get(upper) or value_to_fips.get(upper)
    if fips is None and hasattr(raw, "value"):
        fips = value_to_fips.get(str(raw.value).strip().upper())
    if fips is None:
        raise GeographyConflictError(f"Unknown {var_name}={raw!r}.")
    return fips


@lru_cache(maxsize=1)
def _us_resolver() -> USGeographyResolver:
    return USGeographyResolver(county_resolver=_resolve_pe_county)


def load_block_spine():
    """Load the packaged compact 2020 US block spine via ``microcosm-geo``."""
    return load_us_spine()


@lru_cache(maxsize=1)
def default_ca_block_geoid() -> str:
    """First populated 2020 Census block in California (default household block)."""
    return _us_resolver().default_anchor()


def county_enum_to_fips(values: np.ndarray) -> np.ndarray:
    """Map an array of County enum indices/members/names to 5-digit county_fips."""
    name_to_fips, value_to_fips, idx_to_fips = _county_lookup_tables()
    out = np.empty(len(values), dtype=object)
    for i, raw in enumerate(values):
        if isinstance(raw, (int, np.integer)):
            out[i] = idx_to_fips.get(int(raw), "")
        elif hasattr(raw, "name"):
            out[i] = name_to_fips.get(raw.name, "")
        else:
            text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
            text_u = text.strip().upper()
            out[i] = name_to_fips.get(text_u, value_to_fips.get(text_u, ""))
    return out.astype(str)


def lookup_blocks(block_geoids: np.ndarray) -> USBlockAttributes:
    """Vectorized O(log N) lookup of crosswalk attributes for 15-digit block GEOIDs."""
    return _us_resolver().lookup(block_geoids)


def resolve_block_geoid(constraints: Mapping[str, Any]) -> ResolvedGeography:
    """Resolve any compatible subset of household geographic inputs to one block."""
    res = _us_resolver().resolve(constraints)
    return ResolvedGeography(
        block_geoid=res.anchor,
        state_fips=res.attributes.get("state_fips"),
        county_fips=str(res.attributes.get("county_fips", "")),
        is_outlying_territory=res.is_passthrough,
    )


def _period_to_year_str(period_key: Any) -> str | None:
    text = str(period_key).strip()
    if len(text) >= 4 and text[:4].isdigit():
        return text[:4]
    return None


def _situation_default_year(
    situation: Mapping[str, Any], default_period: Any
) -> str | None:
    if default_period is not None:
        year = _period_to_year_str(default_period)
        if year is not None:
            return year
    for entity_key in ("households", "people", "tax_units", "spm_units", "families"):
        entities = situation.get(entity_key)
        if not isinstance(entities, dict):
            continue
        for entity_data in entities.values():
            if not isinstance(entity_data, dict):
                continue
            for var_name, val in entity_data.items():
                if var_name == "members" or not isinstance(val, dict):
                    continue
                for p_key in val:
                    year = _period_to_year_str(p_key)
                    if year is not None:
                        return year
    return None


def resolve_situation_geography(
    situation: dict[str, Any],
    default_period: Any = None,
) -> dict[str, Any]:
    """Resolve household geographic inputs in a situation dict to ``block_geoid``."""
    households = situation.get("households")
    if not isinstance(households, dict) or not households:
        return situation

    axis_geo_vars: set[str] = set()
    axes = situation.get("axes")
    if isinstance(axes, list):
        for group in axes:
            if isinstance(group, list):
                for ax in group:
                    if isinstance(ax, dict):
                        name = ax.get("name")
                        if name in GEOGRAPHY_CONSTRAINT_VARIABLES:
                            axis_geo_vars.add(name)

    fallback_year = _situation_default_year(situation, default_period)

    for hh_data in households.values():
        if not isinstance(hh_data, dict):
            continue
        supplied_geo_keys = [
            k
            for k in hh_data
            if k in GEOGRAPHY_CONSTRAINT_VARIABLES and k not in axis_geo_vars
        ]
        if not supplied_geo_keys:
            if not axis_geo_vars and fallback_year is not None:
                hh_data["block_geoid"] = {fallback_year: default_ca_block_geoid()}
            continue

        period_constraints: dict[str, dict[str, Any]] = {}
        scalar_constraints: dict[str, Any] = {}
        non_text_county_fips_periods: set[str] = set()

        for key in supplied_geo_keys:
            raw_val = hh_data[key]
            if isinstance(raw_val, dict):
                for p_key, p_val in raw_val.items():
                    y_str = _period_to_year_str(p_key) or str(p_key)
                    if (
                        key == "county_fips"
                        and p_val is not None
                        and not isinstance(p_val, (str, bytes))
                    ):
                        non_text_county_fips_periods.add(y_str)
                    year_dict = period_constraints.setdefault(y_str, {})
                    if key in year_dict and year_dict[key] != p_val:
                        raise GeographyConflictError(
                            f"Conflicting {key} values within year {y_str}: "
                            f"{year_dict[key]!r} vs {p_val!r}."
                        )
                    year_dict[key] = p_val
            else:
                if (
                    key == "county_fips"
                    and raw_val is not None
                    and not isinstance(raw_val, (str, bytes))
                ):
                    non_text_county_fips_periods.add(fallback_year or "")
                scalar_constraints[key] = raw_val

        if period_constraints and scalar_constraints:
            for p_dict in period_constraints.values():
                for k, v in scalar_constraints.items():
                    p_dict.setdefault(k, v)
            scalar_constraints = {}

        if not period_constraints and scalar_constraints:
            p_key = fallback_year if fallback_year is not None else "__scalar__"
            period_constraints[p_key] = scalar_constraints

        if not period_constraints:
            continue

        resolved_blocks: dict[str, str] = {}
        resolved_state_fips: dict[str, int] = {}
        resolved_county_fips: dict[str, str] = {}
        any_territory = False
        any_territory_county = False
        all_outlying = True
        for p_str, p_constraints in period_constraints.items():
            resolved = resolve_block_geoid(p_constraints)
            if resolved.state_fips is not None:
                resolved_state_fips[p_str] = resolved.state_fips
            resolved_county_fips[p_str] = resolved.county_fips
            if resolved.is_outlying_territory:
                any_territory = True
                if resolved.county_fips:
                    any_territory_county = True
                resolved_blocks[p_str] = ""
            else:
                all_outlying = False
                resolved_blocks[p_str] = resolved.block_geoid

        if all_outlying:
            if resolved_state_fips and "state_fips" not in hh_data:
                if "__scalar__" in resolved_state_fips:
                    hh_data["state_fips"] = resolved_state_fips["__scalar__"]
                else:
                    hh_data["state_fips"] = resolved_state_fips
            for alias_key in ("state_code", "state_name", "state_code_str"):
                hh_data.pop(alias_key, None)
            continue

        if "__scalar__" in resolved_blocks:
            hh_data["block_geoid"] = resolved_blocks["__scalar__"]
        else:
            existing_blocks = hh_data.get("block_geoid")
            if isinstance(existing_blocks, dict):
                merged_blocks = {
                    (_period_to_year_str(k) or str(k)): v
                    for k, v in existing_blocks.items()
                }
                merged_blocks.update(resolved_blocks)
                hh_data["block_geoid"] = merged_blocks
            else:
                hh_data["block_geoid"] = resolved_blocks

        if any_territory:
            # Mixed 50-state/PR + outlying territory years (e.g. CA -> GU -> NY):
            # write explicit state_fips for every year alongside empty block_geoid
            # on territory years so territory years never inherit prior state blocks.
            hh_data["state_fips"] = (
                resolved_state_fips["__scalar__"]
                if "__scalar__" in resolved_state_fips
                else resolved_state_fips
            )
            if any_territory_county and not non_text_county_fips_periods:
                hh_data["county_fips"] = (
                    resolved_county_fips["__scalar__"]
                    if "__scalar__" in resolved_county_fips
                    else resolved_county_fips
                )

        for key in supplied_geo_keys:
            if key == "block_geoid":
                continue
            if key == "state_fips" and any_territory:
                continue
            if key == "county_fips":
                if not non_text_county_fips_periods and not any_territory_county:
                    hh_data.pop(key, None)
                continue
            if key in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS:
                hh_data.pop(key, None)

    return situation


def resolve_simulation_geography(simulation) -> None:
    """Resolve flat (build_from_variables) simulation geography inputs to block_geoid."""
    if getattr(simulation, "is_over_dataset", False):
        return

    from policyengine_us.tools.period_branch import delete_input_values

    known_by_var: dict[str, list] = {}
    for var_name in GEOGRAPHY_CONSTRAINT_VARIABLES:
        if var_name not in simulation.tax_benefit_system.variables:
            continue
        holder = simulation.get_holder(var_name)
        periods = list(holder.get_known_periods())
        if periods:
            known_by_var[var_name] = periods

    if set(known_by_var) == {"block_geoid"} or not known_by_var:
        return

    row_constraints_by_year: dict[str, list[dict[str, Any]]] = {}
    n_households = simulation.household.count
    non_text_county_fips_years: set[str] = set()

    for var_name, periods in known_by_var.items():
        holder = simulation.get_holder(var_name)
        for p in periods:
            y_str = _period_to_year_str(p)
            if y_str is None:
                continue
            arr = holder.get_array(p)
            if arr is None:
                continue
            if hasattr(arr, "decode_to_str"):
                vals = arr.decode_to_str().tolist()
            else:
                vals = np.asarray(arr).tolist()
            if var_name == "county_fips":
                if any(v is not None and not isinstance(v, (str, bytes)) for v in vals):
                    non_text_county_fips_years.add(y_str)
            rows = row_constraints_by_year.setdefault(
                y_str, [{} for _ in range(n_households)]
            )
            for idx in range(min(n_households, len(vals))):
                if var_name in rows[idx] and rows[idx][var_name] != vals[idx]:
                    raise GeographyConflictError(
                        f"Conflicting {var_name} values within year {y_str}: "
                        f"{rows[idx][var_name]!r} vs {vals[idx]!r}."
                    )
                rows[idx][var_name] = vals[idx]

    for y_str, rows in row_constraints_by_year.items():
        resolved_results: list[ResolvedGeography] = []
        any_non_territory = False
        any_territory = False
        any_territory_county = False
        for row_dict in rows:
            res = resolve_block_geoid(row_dict)
            if res.is_outlying_territory:
                any_territory = True
                if res.county_fips:
                    any_territory_county = True
            else:
                any_non_territory = True
            resolved_results.append(res)
        if not any_non_territory:
            if any_territory and "state_fips" not in known_by_var:
                sf_vals = [
                    r.state_fips if r.state_fips is not None else 6
                    for r in resolved_results
                ]
                simulation.set_input(
                    "state_fips", y_str, np.array(sf_vals, dtype=np.int32)
                )
            continue
        simulation.set_input(
            "block_geoid",
            y_str,
            np.array([r.block_geoid for r in resolved_results], dtype=str),
        )
        if any_territory:
            sf_vals = [
                r.state_fips if r.state_fips is not None else 6
                for r in resolved_results
            ]
            simulation.set_input(
                "state_fips", y_str, np.array(sf_vals, dtype=np.int32)
            )
            if any_territory_county and y_str not in non_text_county_fips_years:
                simulation.set_input(
                    "county_fips",
                    y_str,
                    np.array([r.county_fips for r in resolved_results], dtype=str),
                )
        for var_name, periods in known_by_var.items():
            if var_name == "block_geoid":
                continue
            if var_name == "state_fips" and any_territory:
                continue
            if var_name == "county_fips" and (
                y_str in non_text_county_fips_years or any_territory_county
            ):
                continue
            if (
                var_name in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS
                or var_name == "county_fips"
            ):
                holder = simulation.get_holder(var_name)
                for p in periods:
                    if _period_to_year_str(p) == y_str:
                        delete_input_values(holder, p)


def sync_post_init_geography_input(
    simulation,
    super_set_input,
    variable_name: str,
    period: Any,
    value: Any,
) -> None:
    """Keep ``block_geoid`` synchronized when a caller mutates geography via ``set_input``."""
    if getattr(simulation, "is_over_dataset", False):
        return
    if getattr(simulation, "_syncing_geo_input", False):
        return
    if variable_name not in GEOGRAPHY_CONSTRAINT_VARIABLES:
        return

    from policyengine_core import periods as pe_periods
    from policyengine_us.tools.period_branch import delete_input_values

    y_str = _period_to_year_str(period)
    if y_str is None:
        return
    p_obj = pe_periods.period(y_str)
    n_hh = simulation.household.count
    arr = np.asarray(value)
    vals = [arr.item()] * n_hh if arr.ndim == 0 else arr.tolist()
    if len(vals) < n_hh:
        vals = vals + [vals[-1]] * (n_hh - len(vals)) if vals else [""] * n_hh

    resolved_list = [resolve_block_geoid({variable_name: v}) for v in vals[:n_hh]]

    simulation._syncing_geo_input = True
    try:
        blocks = np.array([r.block_geoid for r in resolved_list], dtype=str)
        super_set_input("block_geoid", y_str, blocks)
        any_territory = any(r.is_outlying_territory for r in resolved_list)
        if any_territory:
            sf_vals = np.array(
                [r.state_fips if r.state_fips is not None else 6 for r in resolved_list],
                dtype=np.int32,
            )
            super_set_input("state_fips", y_str, sf_vals)
        # Clear stale derived geography inputs & cached calculations so
        # block_geoid (and territory state_fips) govern cleanly.
        keep = {"block_geoid"} | ({"state_fips"} if any_territory else set())
        for var_to_clear in GEOGRAPHY_CONSTRAINT_VARIABLES:
            if var_to_clear in keep:
                continue
            if var_to_clear not in simulation.tax_benefit_system.variables:
                continue
            holder = simulation.get_holder(var_to_clear)
            delete_input_values(holder, p_obj)
            holder.delete_arrays(p_obj)
    finally:
        simulation._syncing_geo_input = False


_GEOGRAPHY_SYNC_INSTALLED = False


def install_geography_spine_sync() -> None:
    """Hook ``SimulationBuilder.build_from_variables`` for flat YAML situations."""
    global _GEOGRAPHY_SYNC_INSTALLED
    if _GEOGRAPHY_SYNC_INSTALLED:
        return
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    original_build_from_variables = SimulationBuilder.build_from_variables

    def wrapped_build_from_variables(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        sim = original_build_from_variables(
            self, tax_benefit_system, input_dict, simulation
        )
        if getattr(tax_benefit_system, "_us_geography_spine", False):
            resolve_simulation_geography(sim)
        return sim

    SimulationBuilder.build_from_variables = wrapped_build_from_variables
    _GEOGRAPHY_SYNC_INSTALLED = True


__all__ = [
    "COUNTY_FLAG_CONDITIONS",
    "GEOGRAPHY_CONSTRAINT_VARIABLES",
    "OUTLYING_TERRITORY_COUNTY_FIPS",
    "OUTLYING_TERRITORY_STATE_FIPS",
    "PLACE_FLAG_CONDITIONS",
    "REDUNDANT_DERIVED_GEOGRAPHY_INPUTS",
    "STATE_CODE_TO_FIPS",
    "STATE_FIPS_TO_CODE",
    "STATE_FLAG_CONDITIONS",
    "BlockAttributes",
    "GeographyConflictError",
    "ResolvedGeography",
    "county_enum_to_fips",
    "default_ca_block_geoid",
    "install_geography_spine_sync",
    "load_block_spine",
    "lookup_blocks",
    "resolve_block_geoid",
    "resolve_simulation_geography",
    "resolve_situation_geography",
]
