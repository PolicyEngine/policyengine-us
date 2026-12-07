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


SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS: frozenset[int] = frozenset({66, 69, 78})


def resolve_block_geoid(constraints: Mapping[str, Any]) -> ResolvedGeography:
    """Resolve any compatible subset of household geographic inputs to one block."""
    res = _us_resolver().resolve(constraints)
    state_fips = res.attributes.get("state_fips")
    if res.is_passthrough and state_fips not in SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS:
        raise GeographyConflictError(
            f"Unsupported US territory state_fips={state_fips!r} "
            f"({res.attributes.get('state_code')!r}); policyengine-us models "
            "the 50 states, DC, PR, GU, MP, and VI."
        )
    return ResolvedGeography(
        block_geoid=res.anchor,
        state_fips=state_fips,
        county_fips=str(res.attributes.get("county_fips", "")),
        is_outlying_territory=res.is_passthrough,
    )


def _period_to_year_str(period_key: Any) -> str | None:
    text = str(period_key).strip()
    if text.startswith("year:") and len(text) >= 9 and text[5:9].isdigit():
        return text[5:9]
    if len(text) >= 4 and text[:4].isdigit():
        return text[:4]
    try:
        from policyengine_core import periods as pe_periods

        return str(pe_periods.period(period_key).start.year)
    except Exception:
        return None


def _canonical_single_us_constraint(key: str, value: Any) -> Any:
    """Canonicalize a single US geo value so equivalent spellings (CA == California) match."""
    from microcosm.geo.countries.us import _normalize_us_constraints

    return _normalize_us_constraints({key: value}, county_resolver=_resolve_pe_county)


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

    # Collect ONLY years where at least one household explicitly supplies a
    # geography constraint. Do NOT include years that only supply non-geography
    # variables (e.g. employment_income), otherwise a single household's
    # implicitly carried future year gets frozen as an explicit input and won't
    # update on post-init set_input edits.
    explicit_geo_years: set[str] = set()
    for hh_data in households.values():
        if not isinstance(hh_data, dict):
            continue
        for k, raw_val in hh_data.items():
            if k not in GEOGRAPHY_CONSTRAINT_VARIABLES or k in axis_geo_vars:
                continue
            if isinstance(raw_val, dict):
                for p_key in raw_val:
                    y_str = _period_to_year_str(p_key)
                    if y_str is not None:
                        explicit_geo_years.add(y_str)
    sorted_geo_years = sorted(explicit_geo_years)

    if axis_geo_vars:
        return situation

    # Pass 1: resolve every household's per-year constraints so cross-household
    # territory/non-territory interactions in the same year can be aligned.
    hh_plans: list[dict[str, Any]] = []
    territory_sf_years: set[str] = set()
    territory_cf_years: set[str] = set()
    non_territory_years: set[str] = set()
    any_scalar_territory = False
    any_scalar_non_territory = False

    for hh_data in households.values():
        if not isinstance(hh_data, dict):
            continue
        supplied_geo_keys = [
            k
            for k in hh_data
            if k in GEOGRAPHY_CONSTRAINT_VARIABLES and k not in axis_geo_vars
        ]
        if not supplied_geo_keys:
            default_bg = default_ca_block_geoid()
            default_years = (
                sorted_geo_years
                if sorted_geo_years
                else ([fallback_year] if fallback_year is not None else [])
            )
            if default_years:
                non_territory_years.update(default_years)
                hh_plans.append(
                    {
                        "hh_data": hh_data,
                        "supplied_geo_keys": [],
                        "resolved_blocks": {y: default_bg for y in default_years},
                        "resolved_state_fips": {y: 6 for y in default_years},
                        "resolved_county_fips": {y: "06001" for y in default_years},
                        "any_territory": False,
                        "any_territory_county": False,
                        "all_outlying": False,
                        "non_text_county_fips_periods": set(),
                    }
                )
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
                    if key in year_dict and _canonical_single_us_constraint(
                        key, year_dict[key]
                    ) != _canonical_single_us_constraint(key, p_val):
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
                if p_str == "__scalar__":
                    any_scalar_territory = True
                else:
                    territory_sf_years.add(p_str)
                if resolved.county_fips:
                    any_territory_county = True
                    if p_str != "__scalar__":
                        territory_cf_years.add(p_str)
                resolved_blocks[p_str] = ""
            else:
                all_outlying = False
                if p_str == "__scalar__":
                    any_scalar_non_territory = True
                else:
                    non_territory_years.add(p_str)
                resolved_blocks[p_str] = resolved.block_geoid

        # Carry forward each household's latest prior-year geography into later
        # years where ANOTHER household explicitly supplied geography.
        if "__scalar__" not in resolved_blocks and sorted_geo_years and resolved_blocks:
            last_bg: str | None = None
            last_sf: int | None = None
            last_cf: str | None = None
            for y in sorted_geo_years:
                if y in resolved_blocks:
                    last_bg = resolved_blocks[y]
                    last_sf = resolved_state_fips.get(y)
                    last_cf = resolved_county_fips.get(y)
                elif last_bg is not None:
                    resolved_blocks[y] = last_bg
                    if last_sf is not None:
                        resolved_state_fips[y] = last_sf
                        if not last_bg:
                            territory_sf_years.add(y)
                    if last_cf is not None:
                        resolved_county_fips[y] = last_cf
                        if not last_bg and last_cf:
                            territory_cf_years.add(y)
                    if last_bg:
                        non_territory_years.add(y)

        hh_plans.append(
            {
                "hh_data": hh_data,
                "supplied_geo_keys": supplied_geo_keys,
                "resolved_blocks": resolved_blocks,
                "resolved_state_fips": resolved_state_fips,
                "resolved_county_fips": resolved_county_fips,
                "any_territory": any_territory,
                "any_territory_county": any_territory_county,
                "all_outlying": all_outlying,
                "non_text_county_fips_periods": non_text_county_fips_periods,
            }
        )

    # Pass 2: emit aligned block_geoid / state_fips / county_fips across households.
    for plan in hh_plans:
        hh_data = plan["hh_data"]
        supplied_geo_keys = plan["supplied_geo_keys"]
        resolved_blocks = plan["resolved_blocks"]
        resolved_state_fips = plan["resolved_state_fips"]
        resolved_county_fips = plan["resolved_county_fips"]
        any_territory = plan["any_territory"]
        any_territory_county = plan["any_territory_county"]
        all_outlying = plan["all_outlying"]
        non_text_county_fips_periods = plan["non_text_county_fips_periods"]

        needs_state_fips = any_territory or bool(
            territory_sf_years & set(resolved_state_fips)
        )
        needs_county_fips = any_territory_county or bool(
            territory_cf_years & set(resolved_county_fips)
        )
        needs_block_geoid = (
            not all_outlying
            or any_scalar_non_territory
            or bool(non_territory_years & set(resolved_blocks))
        )

        if all_outlying and not needs_block_geoid:
            if resolved_state_fips:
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

        if needs_state_fips or any_scalar_territory:
            hh_data["state_fips"] = (
                resolved_state_fips["__scalar__"]
                if "__scalar__" in resolved_state_fips
                else resolved_state_fips
            )
        if needs_county_fips and not non_text_county_fips_periods:
            hh_data["county_fips"] = (
                resolved_county_fips["__scalar__"]
                if "__scalar__" in resolved_county_fips
                else resolved_county_fips
            )

        for key in supplied_geo_keys:
            if key == "block_geoid":
                continue
            if key == "state_fips" and (needs_state_fips or any_scalar_territory):
                continue
            if key == "county_fips":
                if not non_text_county_fips_periods and not needs_county_fips:
                    hh_data.pop(key, None)
                continue
            if key in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS:
                hh_data.pop(key, None)

    return situation


def reconcile_dataset_geography(simulation) -> None:
    """Ensure valid ``block_geoid`` anchors govern over stale dataset columns
    and reject unsupported territory FIPS (e.g. AS = 60) at dataset load.
    """
    # Validate state_fips on ALL datasets (even legacy datasets without block_geoid)
    # so unsupported territories like American Samoa (60) fail at construction.
    if "state_fips" in simulation.tax_benefit_system.variables:
        sf_holder_check = simulation.get_holder("state_fips")
        for p in list(sf_holder_check.get_known_periods()):
            sf_arr = sf_holder_check.get_array(p)
            if sf_arr is None:
                continue
            unsupported = (
                OUTLYING_TERRITORY_STATE_FIPS - SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS
            )
            for val in np.unique(np.asarray(sf_arr)).tolist():
                try:
                    iv = int(val)
                except (TypeError, ValueError):
                    continue
                if iv in unsupported:
                    raise GeographyConflictError(
                        f"Unsupported US territory state_fips={iv!r} "
                        f"({STATE_FIPS_TO_CODE.get(iv)!r}); policyengine-us models "
                        "the 50 states, DC, PR, GU, MP, and VI."
                    )

    if "block_geoid" not in simulation.tax_benefit_system.variables:
        return
    bg_holder = simulation.get_holder("block_geoid")
    bg_periods = list(bg_holder.get_known_periods())
    if not bg_periods:
        return

    from policyengine_us.tools.period_branch import delete_input_values

    derived_vars = [
        v
        for v in GEOGRAPHY_CONSTRAINT_VARIABLES
        if v != "block_geoid" and v in simulation.tax_benefit_system.variables
    ]
    _, _, idx_to_fips = _county_lookup_tables()
    fips_to_county_idx: dict[str, int] = {}
    for c_idx, c_fips in idx_to_fips.items():
        fips_to_county_idx.setdefault(c_fips, c_idx)

    for p in bg_periods:
        bg_arr = bg_holder.get_array(p)
        if bg_arr is None:
            continue
        attrs = lookup_blocks(bg_arr)
        matched = attrs.matched
        if not matched.any():
            continue
        if matched.all():
            for var_name in derived_vars:
                holder = simulation.get_holder(var_name)
                if holder.get_array(p) is not None:
                    delete_input_values(holder, p)
            continue

        # Partial batch (mixed anchored + unanchored rows): patch ONLY matched
        # rows in EVERY loaded derived column (string, int, Enum, boolean) so
        # unanchored legacy rows keep all of their supplied geography intact!
        bg_strs = [
            (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
            for v in np.asarray(bg_arr).tolist()
        ]
        sf_from_bg = np.array(
            [
                int(b[:2])
                if m and len(b) == 15 and b[:2].isascii() and b[:2].isdigit()
                else 0
                for b, m in zip(bg_strs, matched.tolist())
            ],
            dtype=np.int32,
        )
        cf_from_bg = np.array(
            [
                b[:5]
                if m and len(b) == 15 and b[:5].isascii() and b[:5].isdigit()
                else ""
                for b, m in zip(bg_strs, matched.tolist())
            ],
            dtype=str,
        )
        tract_from_bg = np.array(
            [
                b[:11]
                if m and len(b) == 15 and b[:11].isascii() and b[:11].isdigit()
                else ""
                for b, m in zip(bg_strs, matched.tolist())
            ],
            dtype=str,
        )
        zcta_arr = attrs.zcta
        zip3_arr = np.array(
            [z[:3] if len(z) >= 3 else "" for z in zcta_arr.tolist()], dtype=str
        )
        state_code_from_bg = np.array(
            [STATE_FIPS_TO_CODE.get(int(sf), "") for sf in sf_from_bg.tolist()],
            dtype=str,
        )
        str_overrides = {
            "county_fips": cf_from_bg,
            "tract_geoid": tract_from_bg,
            "zcta": zcta_arr,
            "zip_code": zcta_arr,
            "three_digit_zip_code": zip3_arr,
            "place_fips": attrs.place_fips,
            "cbsa_code": attrs.cbsa_code,
            "congressional_district_geoid": attrs.congressional_district_geoid,
            "sldu": attrs.sldu,
            "sldl": attrs.sldl,
            "puma": attrs.puma,
            "school_district": attrs.school_district,
            "state_code_str": state_code_from_bg,
        }
        sf_holder = simulation.get_holder("state_fips")
        if sf_holder.get_array(p) is not None:
            legacy_sf = np.asarray(sf_holder.get_array(p), dtype=np.int32)
            simulation.set_input(
                "state_fips", p, np.where(matched, sf_from_bg, legacy_sf)
            )
        for var_name in derived_vars:
            if var_name == "state_fips":
                continue
            holder = simulation.get_holder(var_name)
            existing = holder.get_array(p)
            if existing is None:
                continue
            if var_name in str_overrides:
                override = str_overrides[var_name]
                existing_arr = np.asarray(existing)
                if existing_arr.dtype.kind in ("i", "u"):
                    override_int = np.array(
                        [
                            int(v) if v and v.isascii() and v.isdigit() else 0
                            for v in override.tolist()
                        ],
                        dtype=existing_arr.dtype,
                    )
                    simulation.set_input(
                        var_name, p, np.where(matched, override_int, existing_arr)
                    )
                else:
                    legacy_str = np.array(
                        [
                            v.decode("utf-8") if isinstance(v, bytes) else str(v)
                            for v in existing_arr.tolist()
                        ],
                        dtype=str,
                    )
                    simulation.set_input(
                        var_name, p, np.where(matched, override, legacy_str)
                    )
            elif var_name in ("state_code", "state_name"):
                enum_cls = holder.variable.possible_values
                legacy_names = (
                    existing.decode_to_str()
                    if hasattr(existing, "decode_to_str")
                    else np.asarray(existing).astype(str)
                )
                patched = np.where(matched, state_code_from_bg, legacy_names)
                simulation.set_input(var_name, p, enum_cls.encode(patched))
            elif var_name == "county":
                enum_cls = holder.variable.possible_values
                legacy_names = (
                    existing.decode_to_str()
                    if hasattr(existing, "decode_to_str")
                    else np.asarray(existing).astype(str)
                )
                county_names_bg = np.array(
                    [
                        enum_cls._member_names_[fips_to_county_idx.get(cf, 0)]
                        for cf in cf_from_bg.tolist()
                    ],
                    dtype=str,
                )
                patched = np.where(matched, county_names_bg, legacy_names)
                simulation.set_input(var_name, p, enum_cls.encode(patched))
            elif var_name == "county_str":
                from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
                    County,
                )

                legacy_str = np.array(
                    [
                        v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        for v in np.asarray(existing).tolist()
                    ],
                    dtype=str,
                )
                county_names_bg = np.array(
                    [
                        County._member_names_[fips_to_county_idx.get(cf, 0)]
                        for cf in cf_from_bg.tolist()
                    ],
                    dtype=str,
                )
                simulation.set_input(
                    var_name, p, np.where(matched, county_names_bg, legacy_str)
                )
            elif var_name in PLACE_FLAG_CONDITIONS:
                req_sf, req_pl = PLACE_FLAG_CONDITIONS[var_name]
                flag_bg = (sf_from_bg == req_sf) & (attrs.place_fips == f"{req_pl:05d}")
                simulation.set_input(
                    var_name,
                    p,
                    np.where(matched, flag_bg, np.asarray(existing, dtype=bool)),
                )
            elif var_name in COUNTY_FLAG_CONDITIONS:
                req_cf = f"{COUNTY_FLAG_CONDITIONS[var_name]:05d}"
                flag_bg = cf_from_bg == req_cf
                simulation.set_input(
                    var_name,
                    p,
                    np.where(matched, flag_bg, np.asarray(existing, dtype=bool)),
                )
            elif var_name in STATE_FLAG_CONDITIONS:
                req_sf = STATE_FLAG_CONDITIONS[var_name]
                flag_bg = sf_from_bg == req_sf
                simulation.set_input(
                    var_name,
                    p,
                    np.where(matched, flag_bg, np.asarray(existing, dtype=bool)),
                )


def resolve_simulation_geography(simulation) -> None:
    """Resolve flat (build_from_variables) simulation geography inputs to block_geoid."""
    if getattr(simulation, "is_over_dataset", False):
        reconcile_dataset_geography(simulation)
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

    if not known_by_var:
        return

    if set(known_by_var) == {"block_geoid"}:
        # Validate explicit block_geoid inputs even when no other geo vars are set.
        holder = simulation.get_holder("block_geoid")
        for p in known_by_var["block_geoid"]:
            arr = holder.get_array(p)
            if arr is None:
                continue
            for raw in np.asarray(arr).tolist():
                text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                text = text.strip()
                if text:
                    resolve_block_geoid({"block_geoid": text})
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
                if var_name in rows[idx] and _canonical_single_us_constraint(
                    var_name, rows[idx][var_name]
                ) != _canonical_single_us_constraint(var_name, vals[idx]):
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
            # Explicitly clear block_geoid for territory-only years so a later
            # territory year (e.g. 2025 CA -> 2026 VI) never inherits an earlier
            # state's block_geoid!
            simulation.set_input(
                "block_geoid",
                y_str,
                np.array([""] * len(resolved_results), dtype=str),
            )
            has_sf_for_year = any(
                _period_to_year_str(p) == y_str
                for p in known_by_var.get("state_fips", ())
            )
            if any_territory and not has_sf_for_year:
                sf_vals = [
                    r.state_fips if r.state_fips is not None else 6
                    for r in resolved_results
                ]
                simulation.set_input(
                    "state_fips", y_str, np.array(sf_vals, dtype=np.int32)
                )
            for alias_var in ("state_code", "state_name", "state_code_str"):
                if alias_var in known_by_var:
                    holder = simulation.get_holder(alias_var)
                    for p in known_by_var[alias_var]:
                        if _period_to_year_str(p) == y_str:
                            delete_input_values(holder, p)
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
            simulation.set_input("state_fips", y_str, np.array(sf_vals, dtype=np.int32))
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


def prepare_post_init_geography_input(
    simulation,
    variable_name: str,
    period: Any,
    value: Any,
) -> dict[str, Any] | None:
    """Validate and resolve a post-init geography ``set_input`` BEFORE mutating state.

    Raises :class:`GeographyConflictError` before any holder is written if the
    new input is invalid. Preserves an existing valid ``block_geoid`` when the
    household already satisfies the newly supplied coarser constraint.
    """
    if getattr(simulation, "is_over_dataset", False):
        return None
    if getattr(simulation, "_syncing_geo_input", False):
        return None
    if variable_name not in GEOGRAPHY_CONSTRAINT_VARIABLES:
        return None

    from policyengine_core import periods as pe_periods

    y_str = _period_to_year_str(period)
    if y_str is None:
        return None
    p_obj = pe_periods.period(y_str)
    n_hh = simulation.household.count
    arr = np.asarray(value)
    vals = [arr.item()] * n_hh if arr.ndim == 0 else arr.tolist()
    if len(vals) < n_hh:
        vals = vals + [vals[-1]] * (n_hh - len(vals)) if vals else [""] * n_hh

    # Check existing block_geoid (and territory county_fips) so setting a
    # compatible coarser constraint (e.g. state_code="CA" on an LA household,
    # or state_code="GU" on a Guam 66010 household) preserves the finer anchor.
    existing_blocks: list[str] = [""] * n_hh
    bg_holder = simulation.get_holder("block_geoid")
    bg_candidates = sorted(
        (kp for kp in bg_holder.get_known_periods() if kp.start <= p_obj.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    for kp in bg_candidates:
        bg_arr = bg_holder.get_array(kp, simulation.branch_name)
        if bg_arr is not None:
            existing_blocks = [
                (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                for v in np.asarray(bg_arr).tolist()[:n_hh]
            ]
            break

    existing_county_fips: list[str] = [""] * n_hh
    cf_holder = simulation.get_holder("county_fips")
    cf_candidates = sorted(
        (kp for kp in cf_holder.get_known_periods() if kp.start <= p_obj.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    for kp in cf_candidates:
        cf_arr = cf_holder.get_array(kp, simulation.branch_name)
        if cf_arr is not None:
            existing_county_fips = [
                (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip().zfill(5)
                if str(v).strip()
                else ""
                for v in np.asarray(cf_arr).tolist()[:n_hh]
            ]
            break

    resolved_list: list[ResolvedGeography] = []
    for idx, v in enumerate(vals[:n_hh]):
        cur_bg = existing_blocks[idx] if idx < len(existing_blocks) else ""
        cur_cf = existing_county_fips[idx] if idx < len(existing_county_fips) else ""
        if variable_name != "block_geoid" and cur_bg:
            try:
                resolved_list.append(
                    resolve_block_geoid({"block_geoid": cur_bg, variable_name: v})
                )
                continue
            except GeographyConflictError:
                pass
        if (
            not cur_bg
            and variable_name != "county_fips"
            and cur_cf in OUTLYING_TERRITORY_COUNTY_FIPS
        ):
            try:
                resolved_list.append(
                    resolve_block_geoid({"county_fips": cur_cf, variable_name: v})
                )
                continue
            except GeographyConflictError:
                pass
        resolved_list.append(resolve_block_geoid({variable_name: v}))

    return {
        "variable_name": variable_name,
        "year_str": y_str,
        "period": p_obj,
        "resolved_list": resolved_list,
    }


def apply_post_init_geography_input(
    simulation,
    super_set_input,
    prepared: dict[str, Any] | None,
) -> None:
    """Apply resolved anchor and invalidate stale calculated caches >= period."""
    if prepared is None:
        return
    from policyengine_core.periods import ETERNITY
    from policyengine_us.tools.period_branch import _input_keys, delete_input_values

    y_str = prepared["year_str"]
    p_obj = prepared["period"]
    resolved_list: list[ResolvedGeography] = prepared["resolved_list"]
    branch = simulation.branch_name
    visible_branches = set(simulation._get_visible_branch_names())

    simulation._syncing_geo_input = True
    try:
        blocks = np.array([r.block_geoid for r in resolved_list], dtype=str)
        super_set_input("block_geoid", y_str, blocks)
        any_territory = any(r.is_outlying_territory for r in resolved_list)
        any_territory_county = any(
            r.is_outlying_territory and bool(r.county_fips) for r in resolved_list
        )
        if any_territory:
            sf_vals = np.array(
                [
                    r.state_fips if r.state_fips is not None else 6
                    for r in resolved_list
                ],
                dtype=np.int32,
            )
            super_set_input("state_fips", y_str, sf_vals)
            if any_territory_county:
                cf_vals = np.array(
                    [r.county_fips for r in resolved_list],
                    dtype=str,
                )
                super_set_input("county_fips", y_str, cf_vals)
        keep = (
            {"block_geoid"}
            | ({"state_fips"} if any_territory else set())
            | ({"county_fips"} if any_territory_county else set())
        )
        for var_to_clear in GEOGRAPHY_CONSTRAINT_VARIABLES:
            if var_to_clear in keep:
                continue
            if var_to_clear not in simulation.tax_benefit_system.variables:
                continue
            holder = simulation.get_holder(var_to_clear)
            for kb in visible_branches:
                delete_input_values(holder, p_obj, branch_name=kb)

        # Invalidate all non-input calculated caches at or after the edited period
        # so warmed taxes/benefits (e.g. state_income_tax, hud_fair_market_rent)
        # and carried-over future years recompute under the new geography, without
        # erasing inherited branch inputs (e.g. employment_income, bedrooms).
        input_keys = _input_keys(simulation)
        eternal_inputs = {(n, b) for n, b, _ in input_keys}
        for pop in simulation.populations.values():
            for var_name, holder in pop._holders.items():
                var = holder.variable
                is_formula_var = bool(var.formulas or var.adds or var.subtracts)
                if (
                    not is_formula_var
                    and var_name not in GEOGRAPHY_CONSTRAINT_VARIABLES
                ):
                    continue
                eternal = var.definition_period == ETERNITY
                for kb, kp in list(holder.get_known_branch_periods()):
                    if kb not in visible_branches:
                        continue
                    if not eternal and kp.start < p_obj.start:
                        continue
                    if var_name in keep and kp.start == p_obj.start and kb == branch:
                        continue
                    is_inp = (
                        (var_name, kb) in eternal_inputs
                        if eternal
                        else (var_name, kb, kp) in input_keys
                    )
                    if is_inp:
                        continue
                    holder._memory_storage._arrays.pop(f"{kb}:{kp}", None)
                    if holder._disk_storage is not None:
                        holder._disk_storage._files.pop(f"{kb}_{kp}", None)
        simulation._fast_cache = {}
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
        if getattr(tax_benefit_system, "_us_geography_spine", False) and isinstance(
            input_dict, Mapping
        ):
            # Pre-validate supplied geography values before Core's Enum.encode
            # so unsupported values (e.g. state_code="AS" or "¹0001") raise
            # GeographyConflictError rather than a bare Enum ValueError.
            for key, raw_val in input_dict.items():
                if key not in GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                if isinstance(raw_val, Mapping):
                    for p_val in raw_val.values():
                        vals = (
                            list(p_val)
                            if isinstance(p_val, (list, tuple, np.ndarray))
                            else [p_val]
                        )
                        for v in vals:
                            if v is not None:
                                resolve_block_geoid({key: v})
                else:
                    vals = (
                        list(raw_val)
                        if isinstance(raw_val, (list, tuple, np.ndarray))
                        else [raw_val]
                    )
                    for v in vals:
                        if v is not None:
                            resolve_block_geoid({key: v})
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
