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

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache, wraps
from typing import Any

import numpy as np
from microcosm.geo.countries.us import (
    COUNTY_FLAG_CONDITIONS,
    CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS,
    MILITARY_POSTAL_STATE_CODES,
    MILITARY_POSTAL_STATE_NAMES,
    MILITARY_POSTAL_ZIP3,
    OUTLYING_TERRITORY_COUNTY_FIPS,
    OUTLYING_TERRITORY_STATE_FIPS,
    OUTLYING_TERRITORY_ZIP3,
    PLACE_FLAG_CONDITIONS,
    STATE_CODE_TO_FIPS,
    STATE_FIPS_TO_CODE,
    STATE_FLAG_CONDITIONS,
    STATE_FULL_NAME_TO_FIPS,
    US_CONSTRAINT_VARIABLES,
    US_DERIVED_VARIABLES,
    USBlockAttributes,
    USGeographyResolver,
    _military_state_for_zip,
    _territory_counties_for_zip,
    _territory_state_for_zip,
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
    state_code: str = ""
    county_fips: str = ""
    is_outlying_territory: bool = False
    preserved_zip_code: str = ""
    preserved_zip3_code: str = ""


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


SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS: frozenset[int] = frozenset({66, 69, 70, 78})
SUPPORTED_PASSTHROUGH_STATE_CODES: frozenset[str] = MILITARY_POSTAL_STATE_CODES


def _military_state_for_zip3(zip3_int: int) -> str | None:
    """Return Armed Forces postal code (AA/AE/AP) for a 3-digit military ZIP prefix."""
    for code, prefixes in MILITARY_POSTAL_ZIP3.items():
        if zip3_int in prefixes:
            return code
    return None


def _exclusive_territory_state_for_zip3(zip3_int: int) -> int | None:
    """Return territory FIPS for an exclusive outlying-territory 3-digit ZIP prefix."""
    # 008 is exclusive to U.S. Virgin Islands (78); 967/969 are shared.
    return 78 if zip3_int == 8 else None


@lru_cache(maxsize=1)
def _us_state_enum_classes() -> dict[str, Any]:
    from policyengine_us.variables.household.demographic.geographic.state_code import (
        StateCode,
    )
    from policyengine_us.variables.household.demographic.geographic.state_name import (
        StateName,
    )

    return {
        "state_code": StateCode,
        "state_name": StateName,
    }


def decode_us_enum_value(var_name: str, val: Any) -> Any:
    """Decode numeric PolicyEngine-US Enum indices for ``state_code``, ``state_name``, and ``county``.

    Keeps numeric FIPS semantics for ``state_fips`` and ``county_fips``.
    """
    if val is None or isinstance(val, bool):
        return val
    if isinstance(val, (int, np.integer)):
        idx = int(val)
        if var_name in ("state_code", "state_name"):
            enum_cls = _us_state_enum_classes()[var_name]
            names = enum_cls._member_names_
            if 0 <= idx < len(names):
                return names[idx]
            raise GeographyConflictError(f"Unknown {var_name}={val!r}.")
        if var_name == "county":
            from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
                County,
            )

            names = County._member_names_
            if 0 <= idx < len(names):
                return None if names[idx] == "UNKNOWN" else names[idx]
            raise GeographyConflictError(f"Unknown {var_name}={val!r}.")
    return val


@lru_cache(maxsize=1)
def _county_suffix_to_states() -> dict[int, tuple[int, ...]]:
    """Map 3-digit county suffix (1..999) -> sorted tuple of state FIPS having that county."""
    from microcosm.geo.countries.us import (
        CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS,
        OUTLYING_TERRITORY_COUNTY_FIPS,
        load_us_spine,
    )

    spine = load_us_spine(None)
    cf_vals = np.unique(spine.int_columns["county_fips"])
    by_suffix: dict[int, list[int]] = {}
    for cf_i in cf_vals.tolist():
        if cf_i >= 1000:
            sf_i = int(cf_i) // 1000
            suf_i = int(cf_i) % 1000
            if suf_i > 0:
                by_suffix.setdefault(suf_i, []).append(sf_i)
    for extra_cf in (
        *CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS.keys(),
        *OUTLYING_TERRITORY_COUNTY_FIPS,
    ):
        cf_i = int(extra_cf)
        sf_i = cf_i // 1000
        suf_i = cf_i % 1000
        if sf_i > 0 and suf_i > 0:
            by_suffix.setdefault(suf_i, []).append(sf_i)
    return {k: tuple(sorted(set(v))) for k, v in by_suffix.items()}


def _has_us_zip3_prefix_constraint(
    decoded_constraints: Mapping[str, Any], spine_path: str | None
) -> bool:
    """Return True if constraints rely on a 3-digit ZIP prefix rather than an exact ZCTA."""
    from microcosm.geo.countries.us import (
        _known_zcta_set,
        _unpopulated_zcta_jurisdictions,
    )

    known_zctas = _known_zcta_set(spine_path)
    unpop_zctas = _unpopulated_zcta_jurisdictions(spine_path)

    def _parse_canonical_postal5(raw_val: Any) -> int | None:
        if raw_val is None or isinstance(raw_val, bool):
            return None
        text = (
            raw_val.decode("utf-8") if isinstance(raw_val, bytes) else str(raw_val)
        ).strip()
        if not text or text.upper() == "UNKNOWN":
            return None
        if "." in text:
            h, _, t = text.partition(".")
            if h.isascii() and h.isdigit() and t and set(t) == {"0"}:
                text = h
        if "-" in text:
            lead, _, tail = text.partition("-")
            if (
                len(lead) == 5
                and lead.isascii()
                and lead.isdigit()
                and len(tail) == 4
                and tail.isascii()
                and tail.isdigit()
            ):
                text = lead
        if len(text) <= 5 and text.isascii() and text.isdigit():
            val_i = int(text)
            return val_i if val_i > 0 else None
        return None

    has_exact = _parse_canonical_postal5(decoded_constraints.get("zcta")) is not None
    zip_is_prefix_fallback = False
    zip_i = _parse_canonical_postal5(decoded_constraints.get("zip_code"))
    if zip_i is not None:
        if zip_i in known_zctas or zip_i in unpop_zctas:
            has_exact = True
        elif 1 <= zip_i <= 99950:
            zip_is_prefix_fallback = True
    raw_zip3 = decoded_constraints.get("three_digit_zip_code")
    zip3_text = (
        ""
        if raw_zip3 is None or isinstance(raw_zip3, bool)
        else (
            raw_zip3.decode("utf-8") if isinstance(raw_zip3, bytes) else str(raw_zip3)
        ).strip()
    )
    has_zip3 = bool(zip3_text) and zip3_text.upper() != "UNKNOWN"
    return (has_zip3 and not has_exact) or (zip_is_prefix_fallback and not has_exact)


def _expand_short_county_for_constraints(
    cf_short: str,
    other_constraints: Mapping[str, Any],
    *,
    fallback_sf: int | None = None,
) -> str:
    """Expand a 1-3 digit county_fips using explicit state, sibling constraints, or fallback state."""
    if not (
        1 <= len(cf_short) <= 3
        and cf_short.isascii()
        and cf_short.isdigit()
        and int(cf_short) > 0
    ):
        return ""
    suf_i = int(cf_short)
    # 1. Explicit state in sibling constraints takes priority.
    raw_sf_d = other_constraints.get("state_fips")
    if raw_sf_d is not None and not isinstance(raw_sf_d, bool):
        try:
            iv = int(raw_sf_d)
            if 1 <= iv <= 99:
                return f"{iv:02d}{suf_i:03d}"
        except (TypeError, ValueError):
            pass
    for sk in ("state_code", "state_name", "state_code_str"):
        if sk in other_constraints and other_constraints[sk] is not None:
            s_tok = str(other_constraints[sk]).strip().upper()
            sf_mapped = STATE_CODE_TO_FIPS.get(s_tok) or STATE_FULL_NAME_TO_FIPS.get(
                s_tok
            )
            if sf_mapped is not None:
                return f"{sf_mapped:02d}{suf_i:03d}"
    # 2. If sibling constraints exist (e.g. in_nyc=True or cross-state zip_code="02861"),
    # evaluate ALL candidate states that have a county/planning-region with this 3-digit suffix.
    has_positive_sibling = any(
        not (isinstance(v, bool) and v is False) for v in other_constraints.values()
    )
    if other_constraints and has_positive_sibling:
        cand_states = list(_county_suffix_to_states().get(suf_i, ()))
        resolver = _us_resolver()
        decoded_other = {
            k: decode_us_enum_value(k, v) for k, v in other_constraints.items()
        }
        matches: list[tuple[int, str]] = []
        for sf_cand in cand_states:
            cf_cand = f"{sf_cand:02d}{suf_i:03d}"
            try:
                resolver.resolve({**decoded_other, "county_fips": cf_cand})
                matches.append((sf_cand, cf_cand))
            except GeographyConflictError:
                continue
        if len(matches) == 1:
            return matches[0][1]
        if len(matches) > 1:
            if fallback_sf is not None:
                for sf_m, cf_m in matches:
                    if sf_m == fallback_sf:
                        return cf_m
            if _has_us_zip3_prefix_constraint(decoded_other, resolver._spine_path):
                raise GeographyConflictError(
                    f"Ambiguous 3-digit ZIP prefix constraints with short "
                    f"county_fips={cf_short!r} span multiple states "
                    f"({', '.join(cf_m for _, cf_m in matches)}); supply "
                    "state_code or 5-digit county_fips."
                )
            return matches[0][1]
        # No state matched both other_constraints and this short county suffix;
        # construct a state-qualified code from other_constraints (or fallback)
        # so the caller raises GeographyConflictError instead of dropping county_fips.
        try:
            inferred_sf = resolver.resolve(decoded_other).attributes.get("state_fips")
            if inferred_sf is not None and 1 <= int(inferred_sf) <= 99:
                return f"{int(inferred_sf):02d}{suf_i:03d}"
        except GeographyConflictError:
            pass
    if fallback_sf is not None and 1 <= fallback_sf <= 99:
        return f"{fallback_sf:02d}{suf_i:03d}"
    return ""


def resolve_block_geoid(constraints: Mapping[str, Any]) -> ResolvedGeography:
    """Resolve any compatible subset of household geographic inputs to one block."""
    decoded = {k: decode_us_enum_value(k, v) for k, v in constraints.items()}
    if "county_fips" in decoded:
        cf_c = _clean_county_fips_cell(decoded["county_fips"])
        if 1 <= len(cf_c) <= 3 and cf_c.isascii() and cf_c.isdigit() and int(cf_c) > 0:
            other_c = {k: v for k, v in decoded.items() if k != "county_fips"}
            expanded = _expand_short_county_for_constraints(cf_c, other_c)
            if expanded:
                decoded["county_fips"] = expanded
    res = _us_resolver().resolve(decoded)
    state_fips = res.attributes.get("state_fips")
    state_code = str(res.attributes.get("state_code", "") or "")
    if (
        res.is_passthrough
        and state_fips not in SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS
        and state_code not in SUPPORTED_PASSTHROUGH_STATE_CODES
    ):
        raise GeographyConflictError(
            f"Unsupported US territory state_fips={state_fips!r} "
            f"({state_code!r}); policyengine-us models "
            "the 50 states, DC, PR, GU, MP, PW, VI, and AA/AE/AP."
        )
    resolved_zip = str(res.attributes.get("zip_code", "") or "")
    resolved_zcta = str(res.attributes.get("zcta", "") or "")
    preserved_zip_code = (
        resolved_zip if (resolved_zip and resolved_zip != resolved_zcta) else ""
    )
    resolved_zip3 = str(res.attributes.get("three_digit_zip_code", "") or "")
    preserved_zip3_code = (
        resolved_zip3
        if (res.is_passthrough and resolved_zip3 and not preserved_zip_code)
        else ""
    )
    return ResolvedGeography(
        block_geoid=res.anchor,
        state_fips=state_fips,
        state_code=state_code,
        county_fips=str(res.attributes.get("county_fips", "")),
        is_outlying_territory=res.is_passthrough,
        preserved_zip_code=preserved_zip_code,
        preserved_zip3_code=preserved_zip3_code,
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

    decoded = decode_us_enum_value(key, value)
    return _normalize_us_constraints({key: decoded}, county_resolver=_resolve_pe_county)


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


def _validate_us_enum_axis(
    ax: Mapping[str, Any],
    group_counts: tuple[int, ...] = (),
) -> None:
    """Reject out-of-range enum axis ordinals BEFORE Core narrows them to int16."""
    name = ax.get("name")
    valid_indices: set[int] | None = None
    if name == "county":
        _, _, idx_to_fips = _county_lookup_tables()
        valid_indices = {0, *idx_to_fips.keys()}
    elif name in ("state_code", "state_name"):
        enum_cls = _us_state_enum_classes().get(name)
        if enum_cls is not None:
            valid_indices = {item.index for item in enum_cls}
    elif name == "state_fips":
        valid_indices = {0, *(k for k in STATE_FIPS_TO_CODE if k != 60)}
    elif name == "congressional_district_geoid":
        lo = ax.get("min")
        hi = ax.get("max")
        cnt = ax.get("count")
        pts_cd: list[int] = []
        for raw_v in (lo, hi):
            if raw_v is not None:
                if isinstance(raw_v, bool):
                    raise GeographyConflictError(
                        f"Invalid {name} axis bound {raw_v!r}."
                    )
                try:
                    f_v = float(raw_v)
                except (TypeError, ValueError):
                    raise GeographyConflictError(
                        f"Invalid {name} axis bound {raw_v!r}."
                    )
                if not np.isfinite(f_v) or not f_v.is_integer() or f_v < 0:
                    raise GeographyConflictError(
                        f"Non-integral {name} axis bound {raw_v!r}."
                    )
                iv = int(f_v)
                if iv > 9999:
                    raise GeographyConflictError(
                        f"Unknown {name} axis value {raw_v!r}."
                    )
                pts_cd.append(iv)
        if lo is not None and hi is not None:
            lo_i = int(float(lo))
            hi_i = int(float(hi))
            counts_to_check_cd: set[int] = set()
            if cnt is not None:
                try:
                    cnt_i = int(cnt)
                    if cnt_i > 0:
                        counts_to_check_cd.add(cnt_i)
                except (TypeError, ValueError):
                    pass
            for gc in group_counts:
                if gc > 0:
                    counts_to_check_cd.add(gc)
            for cnt_i in counts_to_check_cd:
                if cnt_i > 1 and (hi_i - lo_i) % (cnt_i - 1) != 0:
                    raise GeographyConflictError(
                        f"Non-integral {name} axis step from {lo!r} to {hi!r} with count={cnt_i}."
                    )
                step = 0 if cnt_i <= 1 else (hi_i - lo_i) // (cnt_i - 1)
                for k in range(cnt_i):
                    pts_cd.append(lo_i + k * step)
        for cd_pt in set(pts_cd):
            if cd_pt != 0:
                resolve_block_geoid({"congressional_district_geoid": cd_pt})
        return
    if not valid_indices:
        return
    max_idx = max(valid_indices)
    lo = ax.get("min")
    hi = ax.get("max")
    cnt = ax.get("count")
    pts: list[float] = []
    # Always validate explicit min/max bounds directly (Core uses the axis
    # group's count rather than an individual axis's count=1).
    for raw_v in (lo, hi):
        if raw_v is not None:
            if isinstance(raw_v, bool):
                raise GeographyConflictError(f"Invalid {name} axis bound {raw_v!r}.")
            try:
                f_v = float(raw_v)
            except (TypeError, ValueError):
                raise GeographyConflictError(f"Invalid {name} axis bound {raw_v!r}.")
            if not np.isfinite(f_v) or not f_v.is_integer():
                raise GeographyConflictError(
                    f"Non-integral {name} axis bound {raw_v!r} (expected integer 0..{max_idx})."
                )
            pts.append(f_v)
    if lo is not None and hi is not None:
        counts_to_check: set[int] = set()
        if cnt is not None:
            try:
                cnt_i = int(cnt)
                if cnt_i > 0:
                    counts_to_check.add(cnt_i)
            except (TypeError, ValueError):
                pass
        for gc in group_counts:
            if gc > 0:
                counts_to_check.add(gc)
        lo_i = int(float(lo))
        hi_i = int(float(hi))
        for cnt_i in counts_to_check:
            if cnt_i > 1 and (hi_i - lo_i) % (cnt_i - 1) != 0:
                raise GeographyConflictError(
                    f"Non-integral {name} axis step from {lo!r} to {hi!r} with count={cnt_i}."
                )
            step = 0 if cnt_i <= 1 else (hi_i - lo_i) // (cnt_i - 1)
            for k in range(cnt_i):
                pts.append(float(lo_i + k * step))
    for pt in pts:
        if (
            not np.isfinite(pt)
            or not pt.is_integer()
            or pt < 0
            or pt > max_idx
            or int(pt) not in valid_indices
        ):
            raise GeographyConflictError(
                f"Unknown {name} axis ordinal {pt!r} (valid integer 0..{max_idx})."
            )


def _extract_us_axis_context(
    input_dict: Any,
    default_period: Any = None,
) -> tuple[
    dict[tuple[str, str], set[int]],
    dict[str, set[int]],
    int | None,
    dict[int, set[tuple[str, str]]],
]:
    """Extract period-scoped US axis targets and prototype supplied vars."""
    axis_targets_by_var_year: dict[tuple[str, str], set[int]] = {}
    axis_targets_any_year: dict[str, set[int]] = {}
    proto_supplied_var_years: dict[int, set[tuple[str, str]]] = {}
    proto_hh_count: int | None = None
    if not isinstance(input_dict, Mapping):
        return (
            axis_targets_by_var_year,
            axis_targets_any_year,
            proto_hh_count,
            proto_supplied_var_years,
        )
    fallback_year = _situation_default_year(dict(input_dict), default_period)
    axes = input_dict.get("axes")
    if isinstance(axes, (list, tuple)):
        for group in axes:
            if isinstance(group, (list, tuple)):
                group_counts_list: list[int] = []
                for g_ax in group:
                    if isinstance(g_ax, Mapping) and g_ax.get("count") is not None:
                        try:
                            gc_i = int(g_ax["count"])
                            if gc_i > 0:
                                group_counts_list.append(gc_i)
                        except (TypeError, ValueError):
                            pass
                group_counts = tuple(group_counts_list)
                for ax in group:
                    if isinstance(ax, Mapping):
                        name = ax.get("name")
                        if name in GEOGRAPHY_CONSTRAINT_VARIABLES:
                            _validate_us_enum_axis(ax, group_counts=group_counts)
                            idx = int(ax.get("index", 0))
                            ax_year = (
                                _period_to_year_str(ax.get("period")) or fallback_year
                            )
                            if ax_year is not None:
                                axis_targets_by_var_year.setdefault(
                                    (name, ax_year), set()
                                ).add(idx)
                            else:
                                axis_targets_any_year.setdefault(name, set()).add(idx)
    targeted_hh_indices: set[int] = set()
    for idxs in axis_targets_by_var_year.values():
        targeted_hh_indices.update(idxs)
    for idxs in axis_targets_any_year.values():
        targeted_hh_indices.update(idxs)

    households = input_dict.get("households")
    if isinstance(households, Mapping) and households:
        proto_hh_count = len(households)
        for idx, hh_data in enumerate(households.values()):
            if not isinstance(hh_data, Mapping):
                continue
            supplied: set[tuple[str, str]] = set()
            is_targeted = idx in targeted_hh_indices
            for k, raw_val in hh_data.items():
                if k not in GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                # Untargeted households have redundant derived vars resolved
                # into block_geoid and popped during preprocess_situation.
                if not is_targeted and k in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS:
                    continue
                if isinstance(raw_val, Mapping):
                    for p_key in raw_val:
                        y_str = _period_to_year_str(p_key) or str(p_key)
                        supplied.add((k, y_str))
                elif fallback_year is not None:
                    supplied.add((k, fallback_year))
            proto_supplied_var_years[idx] = supplied
    return (
        axis_targets_by_var_year,
        axis_targets_any_year,
        proto_hh_count,
        proto_supplied_var_years,
    )


class _PreprocessedUSSituation(dict):
    """Marker dict subclass preventing double geography resolution on one build."""


_COARSE_US_GEO_KEYS: frozenset[str] = frozenset(
    {
        "state_fips",
        "state_code",
        "state_name",
        "state_code_str",
        "county_fips",
        "county",
        "county_str",
    }
)

_COARSE_US_NORMALIZED_KEYS: frozenset[str] = frozenset(
    {
        "state_fips",
        "military_state_code",
        "county_fips",
        "ct_planning_region",
    }
)


def is_coarse_us_geo_constraints(constraints: Mapping[str, Any]) -> bool:
    """Return True when every effective (non-sentinel) US geo constraint is coarse."""
    if not constraints:
        return True
    from microcosm.geo.countries.us import _normalize_us_constraints

    decoded = {
        k: decode_us_enum_value(k, v)
        for k, v in constraints.items()
        if k in GEOGRAPHY_CONSTRAINT_VARIABLES
    }
    if not decoded:
        return True
    if "county_fips" in decoded:
        cf_c = _clean_county_fips_cell(decoded["county_fips"])
        if 1 <= len(cf_c) <= 3 and cf_c.isascii() and cf_c.isdigit() and int(cf_c) > 0:
            other_c = {k: v for k, v in decoded.items() if k != "county_fips"}
            expanded = _expand_short_county_for_constraints(cf_c, other_c)
            if expanded:
                decoded["county_fips"] = expanded
    try:
        norm_items = _normalize_us_constraints(
            decoded,
            county_resolver=_us_resolver()._county_resolver,
        )
    except Exception:
        return all(k in _COARSE_US_GEO_KEYS for k in decoded)
    return all(k in _COARSE_US_NORMALIZED_KEYS for k, _ in norm_items)


def resolve_situation_geography(
    situation: dict[str, Any],
    default_period: Any = None,
    *,
    inferred_slots_out: dict[str, set[int]] | None = None,
    post_supplied_out: dict[int, set[tuple[str, str]]] | None = None,
    coarse_slots_out: dict[str, set[int]] | None = None,
    inherited_outlying_slots_out: dict[str, set[int]] | None = None,
) -> dict[str, Any]:
    """Resolve household geographic inputs in a situation dict to ``block_geoid``."""
    import copy

    situation = _PreprocessedUSSituation(copy.deepcopy(situation))
    households = situation.get("households")
    if not isinstance(households, dict) or not households:
        if inferred_slots_out is not None:
            inferred_slots_out.clear()
        if post_supplied_out is not None:
            post_supplied_out.clear()
        if coarse_slots_out is not None:
            coarse_slots_out.clear()
        if inherited_outlying_slots_out is not None:
            inherited_outlying_slots_out.clear()
        return situation

    axis_vars_by_hh: dict[int, set[str]] = {}
    axis_targeted_hh_indices: set[int] = set()
    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        for group in axes:
            if isinstance(group, (list, tuple)):
                group_counts_list: list[int] = []
                for g_ax in group:
                    if isinstance(g_ax, Mapping) and g_ax.get("count") is not None:
                        try:
                            gc_i = int(g_ax["count"])
                            if gc_i > 0:
                                group_counts_list.append(gc_i)
                        except (TypeError, ValueError):
                            pass
                group_counts = tuple(group_counts_list)
                for ax in group:
                    if isinstance(ax, Mapping):
                        name = ax.get("name")
                        if name in GEOGRAPHY_CONSTRAINT_VARIABLES:
                            _validate_us_enum_axis(ax, group_counts=group_counts)
                            idx = int(ax.get("index", 0))
                            axis_vars_by_hh.setdefault(idx, set()).add(name)
                            axis_targeted_hh_indices.add(idx)

    fallback_year = _situation_default_year(situation, default_period)

    def _is_blank_us_geo_val(val: Any, key: str | None = None) -> bool:
        if val is None or (isinstance(val, str) and not val.strip()):
            return True
        if key is not None and key in GEOGRAPHY_CONSTRAINT_VARIABLES:
            from microcosm.geo.countries.us import _normalize_us_constraints

            try:
                norm_single = _normalize_us_constraints(
                    {key: decode_us_enum_value(key, val)},
                    county_resolver=_us_resolver()._county_resolver,
                )
            except Exception:
                return False
            if not norm_single:
                return True
        return False

    # Collect ONLY years where at least one household explicitly supplies a
    # non-blank geography constraint (including scalar constraints mapped to fallback_year).
    # Do NOT include years that only supply non-geography variables.
    explicit_geo_years: set[str] = set()
    for hh_idx, hh_data in enumerate(households.values()):
        if not isinstance(hh_data, dict):
            continue
        hh_axis_vars = axis_vars_by_hh.get(hh_idx, set())
        for k, raw_val in hh_data.items():
            if k not in GEOGRAPHY_CONSTRAINT_VARIABLES or k in hh_axis_vars:
                continue
            if isinstance(raw_val, dict):
                for p_key, p_val in raw_val.items():
                    if _is_blank_us_geo_val(p_val, k):
                        continue
                    y_str = _period_to_year_str(p_key)
                    if y_str is not None:
                        explicit_geo_years.add(y_str)
            elif not _is_blank_us_geo_val(raw_val, k) and fallback_year is not None:
                explicit_geo_years.add(fallback_year)
    sorted_geo_years = sorted(explicit_geo_years)

    # Pass 1: resolve every household's per-year constraints so cross-household
    # territory/non-territory interactions in the same year can be aligned.
    hh_plans: list[dict[str, Any]] = []
    inferred_carry_slots: dict[str, set[int]] = {}
    coarse_geo_slots: dict[str, set[int]] = {}
    inherited_outlying_substate_slots: dict[str, set[int]] = {}
    territory_sf_years: set[str] = set()
    territory_cf_years: set[str] = set()
    military_sc_years: set[str] = set()
    non_territory_years: set[str] = set()
    any_scalar_territory = False
    any_scalar_military = False
    any_scalar_non_territory = False

    for hh_idx, hh_data in enumerate(households.values()):
        if not isinstance(hh_data, dict):
            continue
        hh_axis_vars = axis_vars_by_hh.get(hh_idx, set())
        supplied_geo_keys = [
            k
            for k in hh_data
            if k in GEOGRAPHY_CONSTRAINT_VARIABLES and k not in hh_axis_vars
        ]
        if hh_idx in axis_targeted_hh_indices:
            # Validate field syntax for fixed non-axis geography constraints
            # immediately (rejecting malformed values or unsupported territories);
            # defer cross-constraint compatibility (e.g. multi-state non-ZCTA
            # ZIP + state/axis) to per-axis-point resolution in
            # resolve_simulation_geography once SimulationBuilder expands axes.
            unsupported_sf = (
                OUTLYING_TERRITORY_STATE_FIPS - SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS
            )
            for key in supplied_geo_keys:
                raw_val = hh_data[key]
                vals_to_check = (
                    list(raw_val.values()) if isinstance(raw_val, dict) else [raw_val]
                )
                for p_val in vals_to_check:
                    if _is_blank_us_geo_val(p_val):
                        continue
                    canonical = _canonical_single_us_constraint(key, p_val)
                    for ck, cv in canonical:
                        if ck == "state_fips" and int(cv) in unsupported_sf:
                            raise GeographyConflictError(
                                f"Unsupported US territory {key}={p_val!r}; "
                                "policyengine-us models the 50 states, DC, PR, GU, MP, and VI."
                            )
            continue
        if not supplied_geo_keys:
            default_bg = default_ca_block_geoid()
            default_years = sorted(
                set(sorted_geo_years)
                | ({fallback_year} if fallback_year is not None else set())
            )
            if default_years:
                non_territory_years.update(default_years)
                for y in default_years:
                    inferred_carry_slots.setdefault(y, set()).add(hh_idx)
                    coarse_geo_slots.setdefault(y, set()).add(hh_idx)
                hh_plans.append(
                    {
                        "hh_data": hh_data,
                        "supplied_geo_keys": [],
                        "resolved_blocks": {y: default_bg for y in default_years},
                        "resolved_state_fips": {y: 6 for y in default_years},
                        "resolved_state_codes": {y: "CA" for y in default_years},
                        "resolved_county_fips": {y: "06001" for y in default_years},
                        "resolved_zip_codes": {},
                        "resolved_zip3_codes": {},
                        "any_territory": False,
                        "any_territory_county": False,
                        "any_military": False,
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
                    if _is_blank_us_geo_val(p_val, key):
                        continue
                    y_str = _period_to_year_str(p_key) or str(p_key)
                    if (
                        key == "county_fips"
                        and p_val is not None
                        and not isinstance(p_val, (str, bytes))
                        and len(_clean_county_fips_cell(p_val)) >= 4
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
            elif not _is_blank_us_geo_val(raw_val, key):
                if (
                    key == "county_fips"
                    and raw_val is not None
                    and not isinstance(raw_val, (str, bytes))
                    and len(_clean_county_fips_cell(raw_val)) >= 4
                ):
                    non_text_county_fips_periods.add(fallback_year or "")
                scalar_constraints[key] = raw_val

        # Scalar inputs in PolicyEngine belong to fallback_year (default_period),
        # NOT merged into other explicit years.
        if scalar_constraints:
            p_key = fallback_year if fallback_year is not None else "__scalar__"
            target_dict = period_constraints.setdefault(p_key, {})
            for k, v in scalar_constraints.items():
                if k in target_dict and _canonical_single_us_constraint(
                    k, target_dict[k]
                ) != _canonical_single_us_constraint(k, v):
                    raise GeographyConflictError(
                        f"Conflicting {k} values within year {p_key}: "
                        f"{target_dict[k]!r} vs {v!r}."
                    )
                target_dict[k] = v
            scalar_constraints = {}

        if not period_constraints:
            default_bg = default_ca_block_geoid()
            default_years = sorted(
                set(sorted_geo_years)
                | ({fallback_year} if fallback_year is not None else set())
            )
            if default_years:
                non_territory_years.update(default_years)
                for y in default_years:
                    inferred_carry_slots.setdefault(y, set()).add(hh_idx)
                    coarse_geo_slots.setdefault(y, set()).add(hh_idx)
                hh_plans.append(
                    {
                        "hh_data": hh_data,
                        "supplied_geo_keys": supplied_geo_keys,
                        "resolved_blocks": {y: default_bg for y in default_years},
                        "resolved_state_fips": {y: 6 for y in default_years},
                        "resolved_state_codes": {y: "CA" for y in default_years},
                        "resolved_county_fips": {y: "06001" for y in default_years},
                        "resolved_zip_codes": {},
                        "resolved_zip3_codes": {},
                        "any_territory": False,
                        "any_territory_county": False,
                        "any_military": False,
                        "all_outlying": False,
                        "non_text_county_fips_periods": set(),
                    }
                )
            continue

        resolved_blocks: dict[str, str] = {}
        resolved_state_fips: dict[str, int] = {}
        resolved_state_codes: dict[str, str] = {}
        resolved_county_fips: dict[str, str] = {}
        resolved_zip_codes: dict[str, str] = {}
        resolved_zip3_codes: dict[str, str] = {}
        any_territory = False
        any_territory_county = False
        any_military = False
        all_outlying = True
        state_only_keys = {"state_fips", "state_code", "state_name", "state_code_str"}
        prev_outlying_sf: int | None = None
        prev_outlying_mil: str = ""
        prev_outlying_cf: str = ""
        prev_outlying_pz: str = ""
        prev_outlying_pz3: str = ""
        ordered_p_items = (
            list(period_constraints.items())
            if "__scalar__" in period_constraints
            else sorted(period_constraints.items(), key=lambda kv: kv[0])
        )
        for p_str, p_constraints in ordered_p_items:
            coarse_geo_slots.setdefault(p_str, set())
            if is_coarse_us_geo_constraints(p_constraints):
                coarse_geo_slots[p_str].add(hh_idx)
            resolved = resolve_block_geoid(p_constraints)
            cur_cf_val = resolved.county_fips
            cur_pz_val = resolved.preserved_zip_code
            cur_pz3_val = resolved.preserved_zip3_code
            if (
                p_str != "__scalar__"
                and resolved.is_outlying_territory
                and bool(p_constraints)
                and set(p_constraints.keys()) <= state_only_keys
            ):
                inherited_outlying_substate_slots.setdefault(p_str, set()).add(hh_idx)
                if (
                    resolved.state_fips in OUTLYING_TERRITORY_STATE_FIPS
                    and resolved.state_fips == prev_outlying_sf
                    and not cur_cf_val
                    and not cur_pz_val
                    and not cur_pz3_val
                ):
                    cur_cf_val = prev_outlying_cf
                    cur_pz_val = prev_outlying_pz
                    cur_pz3_val = prev_outlying_pz3
                elif (
                    resolved.state_code in SUPPORTED_PASSTHROUGH_STATE_CODES
                    and resolved.state_code == prev_outlying_mil
                    and not cur_pz_val
                    and not cur_pz3_val
                ):
                    cur_pz_val = prev_outlying_pz
                    cur_pz3_val = prev_outlying_pz3
            if resolved.state_fips is not None:
                resolved_state_fips[p_str] = resolved.state_fips
            if resolved.state_code:
                resolved_state_codes[p_str] = resolved.state_code
            resolved_county_fips[p_str] = cur_cf_val
            if cur_pz_val:
                resolved_zip_codes[p_str] = cur_pz_val
            if cur_pz3_val:
                resolved_zip3_codes[p_str] = cur_pz3_val
            if resolved.is_outlying_territory:
                any_territory = True
                if p_str == "__scalar__":
                    any_scalar_territory = True
                else:
                    territory_sf_years.add(p_str)
                if resolved.state_code in SUPPORTED_PASSTHROUGH_STATE_CODES:
                    any_military = True
                    if p_str == "__scalar__":
                        any_scalar_military = True
                    else:
                        military_sc_years.add(p_str)
                if cur_cf_val:
                    any_territory_county = True
                    if p_str != "__scalar__":
                        territory_cf_years.add(p_str)
                elif p_str != "__scalar__" and any_territory_county:
                    # Explicit county-less outlying territory year (e.g. VI + ZIP3 008)
                    # must emit "" in county_fips so later years do not revive an older county.
                    territory_cf_years.add(p_str)
                resolved_blocks[p_str] = ""
                if p_str != "__scalar__":
                    if resolved.state_code in SUPPORTED_PASSTHROUGH_STATE_CODES:
                        prev_outlying_sf = 0
                        prev_outlying_mil = resolved.state_code
                    else:
                        prev_outlying_sf = resolved.state_fips
                        prev_outlying_mil = ""
                    prev_outlying_cf = cur_cf_val
                    prev_outlying_pz = cur_pz_val
                    prev_outlying_pz3 = cur_pz3_val
            else:
                all_outlying = False
                if p_str == "__scalar__":
                    any_scalar_non_territory = True
                else:
                    non_territory_years.add(p_str)
                resolved_blocks[p_str] = resolved.block_geoid
                if p_str != "__scalar__":
                    prev_outlying_sf = None
                    prev_outlying_mil = ""
                    prev_outlying_cf = ""
                    prev_outlying_pz = ""
                    prev_outlying_pz3 = ""

        # Carry forward each household's latest prior-year geography into later
        # years where ANOTHER household explicitly supplied geography, recording
        # carried slots so post-init set_input edits update them dynamically.
        if "__scalar__" not in resolved_blocks and sorted_geo_years and resolved_blocks:
            last_bg: str | None = None
            last_sf: int | None = None
            last_sc: str | None = None
            last_cf: str | None = None
            last_pz: str | None = None
            last_pz3: str | None = None
            last_coarse = False
            for y in sorted_geo_years:
                if y in resolved_blocks:
                    last_bg = resolved_blocks[y]
                    last_sf = resolved_state_fips.get(y)
                    last_sc = resolved_state_codes.get(y)
                    last_cf = resolved_county_fips.get(y)
                    last_pz = resolved_zip_codes.get(y)
                    last_pz3 = resolved_zip3_codes.get(y)
                    last_coarse = hh_idx in coarse_geo_slots.get(y, set())
                elif last_bg is not None:
                    resolved_blocks[y] = last_bg
                    inferred_carry_slots.setdefault(y, set()).add(hh_idx)
                    coarse_geo_slots.setdefault(y, set())
                    if last_coarse:
                        coarse_geo_slots[y].add(hh_idx)
                    if last_sf is not None:
                        resolved_state_fips[y] = last_sf
                        if not last_bg:
                            territory_sf_years.add(y)
                    if last_sc is not None:
                        resolved_state_codes[y] = last_sc
                        if last_sc in SUPPORTED_PASSTHROUGH_STATE_CODES:
                            military_sc_years.add(y)
                    if last_cf is not None:
                        resolved_county_fips[y] = last_cf
                        if not last_bg and last_cf:
                            territory_cf_years.add(y)
                    if last_pz:
                        resolved_zip_codes[y] = last_pz
                    if last_pz3:
                        resolved_zip3_codes[y] = last_pz3
                    if last_bg:
                        non_territory_years.add(y)
        elif "__scalar__" in resolved_blocks and sorted_geo_years:
            if hh_idx in coarse_geo_slots.get("__scalar__", set()):
                for y in sorted_geo_years:
                    coarse_geo_slots.setdefault(y, set()).add(hh_idx)

        hh_plans.append(
            {
                "hh_data": hh_data,
                "supplied_geo_keys": supplied_geo_keys,
                "resolved_blocks": resolved_blocks,
                "resolved_state_fips": resolved_state_fips,
                "resolved_state_codes": resolved_state_codes,
                "resolved_county_fips": resolved_county_fips,
                "resolved_zip_codes": resolved_zip_codes,
                "resolved_zip3_codes": resolved_zip3_codes,
                "any_territory": any_territory,
                "any_territory_county": any_territory_county,
                "any_military": any_military,
                "all_outlying": all_outlying,
                "non_text_county_fips_periods": non_text_county_fips_periods,
            }
        )

    # Pass 2: emit aligned block_geoid / state_fips / county_fips across households.
    preserved_zip_years: set[str] = set()
    any_scalar_preserved_zip = False
    preserved_zip3_years: set[str] = set()
    any_scalar_preserved_zip3 = False
    for plan in hh_plans:
        for p_k in plan["resolved_zip_codes"]:
            if p_k == "__scalar__":
                any_scalar_preserved_zip = True
            else:
                preserved_zip_years.add(p_k)
        for p_k in plan["resolved_zip3_codes"]:
            if p_k == "__scalar__":
                any_scalar_preserved_zip3 = True
            else:
                preserved_zip3_years.add(p_k)
    for plan in hh_plans:
        hh_data = plan["hh_data"]
        supplied_geo_keys = plan["supplied_geo_keys"]
        resolved_blocks = plan["resolved_blocks"]
        resolved_state_fips = plan["resolved_state_fips"]
        resolved_state_codes = plan["resolved_state_codes"]
        resolved_county_fips = plan["resolved_county_fips"]
        resolved_zip_codes = plan["resolved_zip_codes"]
        resolved_zip3_codes = plan["resolved_zip3_codes"]
        any_territory = plan["any_territory"]
        any_territory_county = plan["any_territory_county"]
        any_military = plan["any_military"]
        all_outlying = plan["all_outlying"]
        non_text_county_fips_periods = plan["non_text_county_fips_periods"]

        needs_state_fips = any_territory or bool(
            territory_sf_years & set(resolved_state_fips)
        )
        needs_military_state = (
            any_military
            or any_scalar_military
            or bool(military_sc_years & set(resolved_state_codes))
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
            if needs_military_state and resolved_state_codes:
                hh_data["state_code_str"] = (
                    resolved_state_codes["__scalar__"]
                    if "__scalar__" in resolved_state_codes
                    else resolved_state_codes
                )
            if needs_county_fips and not non_text_county_fips_periods:
                hh_data["county_fips"] = (
                    resolved_county_fips["__scalar__"]
                    if "__scalar__" in resolved_county_fips
                    else resolved_county_fips
                )
            elif (
                needs_county_fips
                and non_text_county_fips_periods
                and isinstance(hh_data.get("county_fips"), dict)
            ):
                cleaned_terr_cf: dict[Any, Any] = {}
                for p_k_cf, p_v_cf in hh_data["county_fips"].items():
                    y_cf = _period_to_year_str(p_k_cf) or str(p_k_cf)
                    if y_cf in non_text_county_fips_periods:
                        cleaned_terr_cf[p_k_cf] = p_v_cf
                    elif y_cf in resolved_county_fips and resolved_county_fips[y_cf]:
                        cleaned_terr_cf[p_k_cf] = resolved_county_fips[y_cf]
                for y_rcf, rcf_val in resolved_county_fips.items():
                    if (
                        y_rcf != "__scalar__"
                        and (rcf_val or y_rcf in territory_cf_years)
                        and y_rcf not in cleaned_terr_cf
                        and not any(
                            (_period_to_year_str(pk) or str(pk)) == y_rcf
                            for pk in cleaned_terr_cf
                        )
                    ):
                        cleaned_terr_cf[y_rcf] = rcf_val
                hh_data["county_fips"] = cleaned_terr_cf
            if resolved_zip_codes:
                hh_data["zip_code"] = (
                    resolved_zip_codes["__scalar__"]
                    if "__scalar__" in resolved_zip_codes
                    else resolved_zip_codes
                )
            if resolved_zip3_codes:
                hh_data["three_digit_zip_code"] = (
                    resolved_zip3_codes["__scalar__"]
                    if "__scalar__" in resolved_zip3_codes
                    else resolved_zip3_codes
                )
            for alias_key in ("state_code", "state_name", "state_code_str"):
                if alias_key == "state_code_str" and needs_military_state:
                    continue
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
                    if not _is_blank_us_geo_val(v)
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
        if needs_military_state and resolved_state_codes:
            hh_data["state_code_str"] = (
                resolved_state_codes["__scalar__"]
                if "__scalar__" in resolved_state_codes
                else resolved_state_codes
            )
        if needs_county_fips and not non_text_county_fips_periods:
            hh_data["county_fips"] = (
                resolved_county_fips["__scalar__"]
                if "__scalar__" in resolved_county_fips
                else resolved_county_fips
            )

        needs_zip_code = (
            bool(resolved_zip_codes)
            or any_scalar_preserved_zip
            or bool(preserved_zip_years & set(resolved_blocks))
        )
        if needs_zip_code:
            if "__scalar__" in resolved_zip_codes:
                hh_data["zip_code"] = resolved_zip_codes["__scalar__"]
            elif "__scalar__" in resolved_blocks:
                bg_s = resolved_blocks["__scalar__"]
                hh_data["zip_code"] = (
                    str(lookup_blocks(np.array([bg_s], dtype=str)).zcta[0])
                    if bg_s
                    else ""
                )
            else:
                z_map: dict[str, str] = {}
                for p_k, bg_v in resolved_blocks.items():
                    if p_k in resolved_zip_codes:
                        z_map[p_k] = resolved_zip_codes[p_k]
                    elif p_k in preserved_zip_years:
                        z_map[p_k] = (
                            str(lookup_blocks(np.array([bg_v], dtype=str)).zcta[0])
                            if bg_v
                            else ""
                        )
                if z_map:
                    hh_data["zip_code"] = z_map

        needs_zip3_code = (
            bool(resolved_zip3_codes)
            or any_scalar_preserved_zip3
            or bool(preserved_zip3_years & set(resolved_blocks))
        )
        if needs_zip3_code:
            if "__scalar__" in resolved_zip3_codes:
                hh_data["three_digit_zip_code"] = resolved_zip3_codes["__scalar__"]
            elif "__scalar__" in resolved_blocks:
                bg_s = resolved_blocks["__scalar__"]
                z_s = resolved_zip_codes.get("__scalar__") or (
                    str(lookup_blocks(np.array([bg_s], dtype=str)).zcta[0])
                    if bg_s
                    else ""
                )
                hh_data["three_digit_zip_code"] = z_s[:3] if len(z_s) >= 3 else ""
            else:
                z3_map: dict[str, str] = {}
                for p_k, bg_v in resolved_blocks.items():
                    if p_k in resolved_zip3_codes:
                        z3_map[p_k] = resolved_zip3_codes[p_k]
                    elif p_k in preserved_zip3_years:
                        z_s = resolved_zip_codes.get(p_k) or (
                            str(lookup_blocks(np.array([bg_v], dtype=str)).zcta[0])
                            if bg_v
                            else ""
                        )
                        z3_map[p_k] = z_s[:3] if len(z_s) >= 3 else ""
                if z3_map:
                    hh_data["three_digit_zip_code"] = z3_map

        for key in supplied_geo_keys:
            if key == "block_geoid":
                continue
            if key == "state_fips" and (needs_state_fips or any_scalar_territory):
                continue
            if key == "state_code_str" and needs_military_state:
                continue
            if key == "county_fips":
                if not non_text_county_fips_periods and not needs_county_fips:
                    hh_data.pop(key, None)
                elif non_text_county_fips_periods and isinstance(
                    hh_data.get(key), dict
                ):
                    cleaned_cf_dict: dict[Any, Any] = {}
                    for p_k_cf, p_v_cf in hh_data[key].items():
                        y_cf = _period_to_year_str(p_k_cf) or str(p_k_cf)
                        if y_cf in non_text_county_fips_periods:
                            cleaned_cf_dict[p_k_cf] = p_v_cf
                        elif (
                            y_cf in resolved_county_fips and resolved_county_fips[y_cf]
                        ):
                            cleaned_cf_dict[p_k_cf] = resolved_county_fips[y_cf]
                    for y_rcf, rcf_val in resolved_county_fips.items():
                        if (
                            y_rcf != "__scalar__"
                            and (rcf_val or y_rcf in territory_cf_years)
                            and y_rcf not in cleaned_cf_dict
                            and not any(
                                (_period_to_year_str(pk) or str(pk)) == y_rcf
                                for pk in cleaned_cf_dict
                            )
                        ):
                            cleaned_cf_dict[y_rcf] = rcf_val
                    hh_data[key] = cleaned_cf_dict
                continue
            if key == "zip_code" and needs_zip_code:
                continue
            if key == "three_digit_zip_code" and needs_zip3_code:
                continue
            if key in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS:
                hh_data.pop(key, None)

    if inferred_slots_out is not None:
        inferred_slots_out.clear()
        for y, idxs in inferred_carry_slots.items():
            inferred_slots_out[y] = set(idxs)
    if coarse_slots_out is not None:
        coarse_slots_out.clear()
        for y, idxs in coarse_geo_slots.items():
            coarse_slots_out[y] = set(idxs)
    if inherited_outlying_slots_out is not None:
        inherited_outlying_slots_out.clear()
        for y, idxs in inherited_outlying_substate_slots.items():
            inherited_outlying_slots_out[y] = set(idxs)

    if post_supplied_out is not None:
        post_supplied_out.clear()
        for hh_idx, hh_data in enumerate(households.values()):
            if not isinstance(hh_data, dict):
                continue
            supplied_pairs: set[tuple[str, str]] = set()
            for k, raw_val in hh_data.items():
                if k not in GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                if isinstance(raw_val, dict):
                    for p_key in raw_val:
                        y_p = _period_to_year_str(p_key) or str(p_key)
                        supplied_pairs.add((k, y_p))
                elif fallback_year is not None:
                    supplied_pairs.add((k, fallback_year))
            post_supplied_out[hh_idx] = supplied_pairs

    return situation


def _clean_geo_str(v: Any) -> str:
    """Convert a cell value to a stripped string, treating None/NaN/NA as ''."""
    if v is None:
        return ""
    if isinstance(v, bytes):
        return v.decode("utf-8").strip()
    if isinstance(v, (float, np.floating)) and np.isnan(v):
        return ""
    if type(v).__name__ in ("NAType", "NaTType"):
        return ""
    text = str(v).strip()
    if text.lower() in ("nan", "none", "<na>", "nat"):
        return ""
    return text


def _patch_us_derived_columns_for_rows(
    simulation,
    period,
    bg_strs: list[str],
    matched_mask: np.ndarray,
    *,
    derived_vars: list[str],
    fips_to_county_idx: dict[str, int],
    attrs: BlockAttributes | None = None,
    super_set_input=None,
    explicit_sf: np.ndarray | None = None,
    explicit_cf: np.ndarray | None = None,
    explicit_state_codes: Sequence[str] | None = None,
    preserved_zips: Sequence[str] | None = None,
    preserved_zip3s: Sequence[str] | None = None,
    input_keys: set | None = None,
    visible_branches: set[str] | None = None,
) -> None:
    """Patch ``matched_mask`` rows of all loaded derived US geography columns."""
    set_fn = super_set_input if super_set_input is not None else simulation.set_input
    if attrs is None:
        attrs = lookup_blocks(np.array(bg_strs, dtype=str))
    sf_from_bg = np.array(
        [
            int(b[:2])
            if m and len(b) == 15 and b[:2].isascii() and b[:2].isdigit()
            else (
                int(explicit_sf[i])
                if m and explicit_sf is not None and i < len(explicit_sf)
                else 0
            )
            for i, (b, m) in enumerate(zip(bg_strs, matched_mask.tolist()))
        ],
        dtype=np.int32,
    )
    cf_from_bg = np.array(
        [
            b[:5]
            if m and len(b) == 15 and b[:5].isascii() and b[:5].isdigit()
            else (
                str(explicit_cf[i])
                if m and explicit_cf is not None and i < len(explicit_cf)
                else ""
            )
            for i, (b, m) in enumerate(zip(bg_strs, matched_mask.tolist()))
        ],
        dtype=str,
    )
    tract_from_bg = np.array(
        [
            b[:11]
            if m and len(b) == 15 and b[:11].isascii() and b[:11].isdigit()
            else ""
            for b, m in zip(bg_strs, matched_mask.tolist())
        ],
        dtype=str,
    )
    zcta_arr = attrs.zcta
    if preserved_zips is not None and any(preserved_zips):
        zip_arr = np.array(
            [
                str(preserved_zips[i])
                if i < len(preserved_zips) and preserved_zips[i]
                else str(z or "")
                for i, z in enumerate(zcta_arr.tolist())
            ],
            dtype=str,
        )
    else:
        zip_arr = zcta_arr
    zip3_arr = np.array(
        [
            (
                str(preserved_zip3s[i])
                if preserved_zip3s is not None
                and i < len(preserved_zip3s)
                and preserved_zip3s[i]
                else (z[:3] if len(z) >= 3 else "")
            )
            for i, z in enumerate(zip_arr.tolist())
        ],
        dtype=str,
    )
    state_code_from_bg = np.array(
        [
            (
                str(explicit_state_codes[i])
                if explicit_state_codes is not None
                and i < len(explicit_state_codes)
                and explicit_state_codes[i]
                else STATE_FIPS_TO_CODE.get(int(sf), "")
            )
            for i, sf in enumerate(sf_from_bg.tolist())
        ],
        dtype=str,
    )
    str_overrides = {
        "county_fips": cf_from_bg,
        "tract_geoid": tract_from_bg,
        "zcta": zcta_arr,
        "zip_code": zip_arr,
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
    branch = getattr(simulation, "branch_name", "default")

    def _is_active_input(vname: str) -> bool:
        if input_keys is None or visible_branches is None:
            return True
        return any((vname, kb, period) in input_keys for kb in visible_branches)

    sf_holder = simulation.get_holder("state_fips")
    existing_sf = sf_holder.get_array(period, branch)
    if existing_sf is not None and _is_active_input("state_fips"):
        legacy_sf = np.asarray(existing_sf, dtype=np.int32)
        set_fn("state_fips", period, np.where(matched_mask, sf_from_bg, legacy_sf))
    for var_name in derived_vars:
        if var_name == "state_fips":
            continue
        if not _is_active_input(var_name):
            continue
        holder = simulation.get_holder(var_name)
        existing = holder.get_array(period, branch)
        if existing is None:
            continue
        if var_name in str_overrides:
            override = str_overrides[var_name]
            existing_arr = np.asarray(existing)
            if existing_arr.dtype.kind in ("i", "u"):
                override_int = np.array(
                    [
                        int(v)
                        if isinstance(v, (int, np.integer))
                        else (
                            int(s)
                            if (
                                s := (
                                    v.decode("utf-8")
                                    if isinstance(v, bytes)
                                    else str(v)
                                ).strip()
                            )
                            and s.isascii()
                            and s.isdigit()
                            else 0
                        )
                        for v in override.tolist()
                    ],
                    dtype=existing_arr.dtype,
                )
                set_fn(
                    var_name,
                    period,
                    np.where(matched_mask, override_int, existing_arr),
                )
            elif existing_arr.dtype == object:
                patched_obj = np.empty(len(existing_arr), dtype=object)
                for i, (m, ov, orig) in enumerate(
                    zip(
                        matched_mask.tolist(),
                        override.tolist(),
                        existing_arr.tolist(),
                    )
                ):
                    patched_obj[i] = ov if m else orig
                set_fn(var_name, period, patched_obj)
            else:
                legacy_str = np.array(
                    [
                        v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        for v in existing_arr.tolist()
                    ],
                    dtype=str,
                )
                set_fn(
                    var_name,
                    period,
                    np.where(matched_mask, override, legacy_str),
                )
        elif var_name in ("state_code", "state_name"):
            enum_cls = holder.variable.possible_values
            legacy_names = (
                existing.decode_to_str()
                if hasattr(existing, "decode_to_str")
                else np.asarray(existing).astype(str)
            )
            patched = np.where(matched_mask, state_code_from_bg, legacy_names)
            set_fn(var_name, period, enum_cls.encode(patched))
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
            patched = np.where(matched_mask, county_names_bg, legacy_names)
            set_fn(var_name, period, enum_cls.encode(patched))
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
            set_fn(
                var_name,
                period,
                np.where(matched_mask, county_names_bg, legacy_str),
            )
        elif var_name in PLACE_FLAG_CONDITIONS:
            req_sf, req_pl = PLACE_FLAG_CONDITIONS[var_name]
            flag_bg = (sf_from_bg == req_sf) & (attrs.place_fips == f"{req_pl:05d}")
            set_fn(
                var_name,
                period,
                np.where(matched_mask, flag_bg, np.asarray(existing, dtype=bool)),
            )
        elif var_name in COUNTY_FLAG_CONDITIONS:
            req_cf = f"{COUNTY_FLAG_CONDITIONS[var_name]:05d}"
            flag_bg = cf_from_bg == req_cf
            set_fn(
                var_name,
                period,
                np.where(matched_mask, flag_bg, np.asarray(existing, dtype=bool)),
            )
        elif var_name in STATE_FLAG_CONDITIONS:
            req_sf = STATE_FLAG_CONDITIONS[var_name]
            flag_bg = sf_from_bg == req_sf
            set_fn(
                var_name,
                period,
                np.where(matched_mask, flag_bg, np.asarray(existing, dtype=bool)),
            )


def reconcile_dataset_geography(
    simulation,
    *,
    preserve_barriers: Mapping[str, set[int]] | None = None,
    preserve_explicit_moves: Mapping[str, set[int]] | None = None,
    preserve_dataset_constraints: Mapping[str, Mapping[int, Mapping[str, Any]]]
    | None = None,
    preserve_inferred_only: Mapping[str, set[int]] | None = None,
) -> None:
    """Ensure valid ``block_geoid`` anchors govern over stale dataset columns
    (including across multi-year carry) and reject unsupported territories
    (e.g. AS = 60 / county_fips='60010') at dataset load.
    """
    unsupported = (
        OUTLYING_TERRITORY_STATE_FIPS - SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS
    )
    unsupported_codes = {
        STATE_FIPS_TO_CODE[sf] for sf in unsupported if sf in STATE_FIPS_TO_CODE
    }

    # Validate state_fips, county_fips, and state_code/name on ALL datasets
    # (even legacy datasets without block_geoid) so unsupported territories
    # like American Samoa (60 / 60010) fail at construction.
    if "state_fips" in simulation.tax_benefit_system.variables:
        sf_holder_check = simulation.get_holder("state_fips")
        for p in list(sf_holder_check.get_known_periods()):
            sf_arr = sf_holder_check.get_array(p)
            if sf_arr is None:
                continue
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

    if "county_fips" in simulation.tax_benefit_system.variables:
        cf_holder_check = simulation.get_holder("county_fips")
        for p in list(cf_holder_check.get_known_periods()):
            cf_arr = cf_holder_check.get_array(p)
            if cf_arr is None:
                continue
            for val in np.asarray(cf_arr).tolist():
                text = _clean_county_fips_cell(val)
                if len(text) == 5 and text.isascii() and text.isdigit():
                    sf = int(text[:2])
                    if sf in unsupported:
                        raise GeographyConflictError(
                            f"Unsupported US territory county_fips={val!r} "
                            f"({STATE_FIPS_TO_CODE.get(sf)!r}); policyengine-us models "
                            "the 50 states, DC, PR, GU, MP, PW, VI, and AA/AE/AP."
                        )

    for state_var in ("state_code", "state_name", "state_code_str"):
        if state_var not in simulation.tax_benefit_system.variables:
            continue
        st_holder = simulation.get_holder(state_var)
        for p in list(st_holder.get_known_periods()):
            st_arr = st_holder.get_array(p)
            if st_arr is None:
                continue
            vals = (
                st_arr.decode_to_str().tolist()
                if hasattr(st_arr, "decode_to_str")
                else np.asarray(st_arr).tolist()
            )
            for val in vals:
                text = (
                    (val.decode("utf-8") if isinstance(val, bytes) else str(val))
                    .strip()
                    .upper()
                )
                if text in unsupported_codes or text == "AMERICAN SAMOA":
                    raise GeographyConflictError(
                        f"Unsupported US territory {state_var}={val!r}; "
                        "policyengine-us models the 50 states, DC, PR, GU, MP, and VI."
                    )

    for county_var in ("county", "county_str"):
        if county_var not in simulation.tax_benefit_system.variables:
            continue
        c_holder = simulation.get_holder(county_var)
        for p in list(c_holder.get_known_periods()):
            c_arr = c_holder.get_array(p)
            if c_arr is None:
                continue
            fips_arr = county_enum_to_fips(np.asarray(c_arr))
            for fips_val in fips_arr.tolist():
                text = _clean_geo_str(fips_val)
                if len(text) == 5 and text.isascii() and text.isdigit():
                    sf = int(text[:2])
                    if sf in unsupported:
                        raise GeographyConflictError(
                            f"Unsupported US territory {county_var} (FIPS {text!r}, "
                            f"{STATE_FIPS_TO_CODE.get(sf)!r}); policyengine-us models "
                            "the 50 states, DC, PR, GU, MP, and VI."
                        )

    def _normalize_integral_str_cell(raw_val: Any) -> str:
        if raw_val is None or isinstance(raw_val, bool):
            return ""
        if isinstance(raw_val, (float, np.floating)):
            if np.isnan(raw_val):
                return ""
            if float(raw_val).is_integer():
                raw_val = int(raw_val)
        s = _clean_geo_str(raw_val)
        if not s or s.lower() in ("nan", "none", "<na>", "unknown"):
            return ""
        if "." in s:
            lead_f, _, frac_f = s.partition(".")
            if (
                lead_f.isascii()
                and lead_f.isdigit()
                and frac_f
                and set(frac_f) == {"0"}
            ):
                s = lead_f
        return s

    def _normalize_zip5_cell(raw_val: Any) -> str:
        if raw_val is None or isinstance(raw_val, bool):
            return ""
        if isinstance(raw_val, (float, np.floating)):
            if np.isnan(raw_val):
                return ""
            if float(raw_val).is_integer():
                raw_val = int(raw_val)
        zs = _clean_geo_str(raw_val)
        if not zs or zs.upper() == "UNKNOWN":
            return ""
        if "." in zs:
            lead_f, _, frac_f = zs.partition(".")
            if (
                lead_f.isascii()
                and lead_f.isdigit()
                and frac_f
                and set(frac_f) == {"0"}
            ):
                zs = lead_f
        if "-" in zs:
            lead, _, tail = zs.partition("-")
            if (
                len(lead) == 5
                and lead.isascii()
                and lead.isdigit()
                and len(tail) == 4
                and tail.isascii()
                and tail.isdigit()
            ):
                zs = lead
        if zs.isascii() and zs.isdigit() and 1 <= int(zs) <= 99950:
            return zs.zfill(5)
        return ""

    for zip_var in ("zip_code", "zcta"):
        if zip_var not in simulation.tax_benefit_system.variables:
            continue
        z_holder_check = simulation.get_holder(zip_var)
        for p in list(z_holder_check.get_known_periods()):
            z_arr_check = z_holder_check.get_array(p)
            if z_arr_check is None:
                continue
            for val in np.asarray(z_arr_check).tolist():
                z_norm = _normalize_zip5_cell(val)
                if z_norm:
                    z_sf = _territory_state_for_zip(int(z_norm))
                    if z_sf in unsupported:
                        raise GeographyConflictError(
                            f"Unsupported US territory {zip_var}={val!r} "
                            f"({STATE_FIPS_TO_CODE.get(z_sf)!r}); policyengine-us models "
                            "the 50 states, DC, PR, GU, MP, PW, VI, and AA/AE/AP."
                        )

    if "block_geoid" not in simulation.tax_benefit_system.variables:
        return
    bg_holder = simulation.get_holder("block_geoid")
    bg_periods = list(bg_holder.get_known_periods())

    # Reject synthetic unsupported-territory block_geoid prefixes (e.g. AS '60...').
    for p in bg_periods:
        bg_check = bg_holder.get_array(p)
        if bg_check is None:
            continue
        for raw in np.asarray(bg_check).tolist():
            if isinstance(raw, (int, np.integer)) and not isinstance(raw, bool):
                iv = int(raw)
                text = str(iv).zfill(15) if iv > 0 else ""
            elif (
                isinstance(raw, (float, np.floating))
                and np.isfinite(raw)
                and float(raw).is_integer()
            ):
                iv = int(raw)
                text = str(iv).zfill(15) if iv > 0 else ""
            else:
                text = _clean_geo_str(raw)
            if len(text) >= 2 and text[:2].isascii() and text[:2].isdigit():
                sf = int(text[:2])
                if sf in unsupported:
                    raise GeographyConflictError(
                        f"Unsupported US territory block_geoid={text!r} "
                        f"({STATE_FIPS_TO_CODE.get(sf)!r}); policyengine-us models "
                        "the 50 states, DC, PR, GU, MP, and VI."
                    )

    from policyengine_us.tools.period_branch import delete_input_values

    derived_vars = [
        v
        for v in GEOGRAPHY_CONSTRAINT_VARIABLES
        if v != "block_geoid" and v in simulation.tax_benefit_system.variables
    ]

    # Iterate across ALL known periods (block_geoid + derived geo variables) in
    # chronological order so a valid block_geoid or explicit county/place/state
    # move in one year carries forward and clears/patches stale columns in later years!
    all_periods_set = set(bg_periods)
    for var_name in derived_vars:
        all_periods_set.update(simulation.get_holder(var_name).get_known_periods())
    if preserve_dataset_constraints:
        from policyengine_core import periods as pe_periods

        for y_c in preserve_dataset_constraints:
            try:
                all_periods_set.add(pe_periods.period(y_c))
            except Exception:
                pass
    if not all_periods_set:
        return

    _, _, idx_to_fips = _county_lookup_tables()
    fips_to_county_idx: dict[str, int] = {}
    for c_idx, c_fips in idx_to_fips.items():
        fips_to_county_idx.setdefault(c_fips, c_idx)

    all_periods = sorted(all_periods_set, key=lambda kp: (kp.start, str(kp)))

    n_hh = simulation.household.count
    prev_bg_by_hh: list[str] = [""] * n_hh
    prev_sf_by_hh: list[int] = [0] * n_hh
    prev_mil_code_by_hh: list[str] = [""] * n_hh
    prev_cf_by_hh: list[str] = [""] * n_hh
    prev_place_by_hh: list[str] = [""] * n_hh
    prev_zip_by_hh: list[str] = [""] * n_hh
    prev_zip3_by_hh: list[str] = [""] * n_hh
    prev_explicit_sf_by_hh: list[set[tuple[str, int]]] = [set() for _ in range(n_hh)]
    prev_stale_sf_by_hh: list[set[tuple[str, int]]] = [set() for _ in range(n_hh)]
    prev_stale_mil_by_hh: list[set[tuple[str, str]]] = [set() for _ in range(n_hh)]
    prev_stale_flags_by_hh: list[set[tuple[str, bool]]] = [set() for _ in range(n_hh)]
    prev_explicit_cf_by_hh: list[str] = [""] * n_hh
    prev_explicit_county_alias_by_hh: list[str] = [""] * n_hh
    prev_explicit_place_by_hh: list[str] = [""] * n_hh
    prev_explicit_tract_by_hh: list[str] = [""] * n_hh
    prev_explicit_zip_by_hh: list[str] = [""] * n_hh
    prev_explicit_zcta_by_hh: list[str] = [""] * n_hh
    prev_explicit_zip3_by_hh: list[str] = [""] * n_hh
    prev_stale_zip_by_hh: list[str] = [""] * n_hh
    prev_stale_zcta_by_hh: list[str] = [""] * n_hh
    prev_stale_zip3_by_hh: list[str] = [""] * n_hh
    prev_explicit_districts_by_hh: list[dict[str, Any]] = [{} for _ in range(n_hh)]
    _US_EXTRA_DISTRICT_VARS = (
        "school_district",
        "congressional_district_geoid",
        "cbsa_code",
        "puma",
        "sldu",
        "sldl",
    )
    extra_district_holders = {
        dv: simulation.get_holder(dv)
        for dv in _US_EXTRA_DISTRICT_VARS
        if dv in simulation.tax_benefit_system.variables
    }
    ds_resolve_cache: dict[tuple[tuple[str, Any], ...], Any] = {}

    def _resolve_ds_cached(constraints: Mapping[str, Any]):
        key = tuple(sorted(constraints.items()))
        if key in ds_resolve_cache:
            res_or_exc = ds_resolve_cache[key]
            if isinstance(res_or_exc, Exception):
                raise res_or_exc
            return res_or_exc
        try:
            res = resolve_block_geoid(constraints)
            ds_resolve_cache[key] = res
            return res
        except GeographyConflictError as exc:
            ds_resolve_cache[key] = exc
            raise

    tract_holder = (
        simulation.get_holder("tract_geoid")
        if "tract_geoid" in simulation.tax_benefit_system.variables
        else None
    )
    sf_holder = (
        simulation.get_holder("state_fips")
        if "state_fips" in simulation.tax_benefit_system.variables
        else None
    )
    scs_holder = (
        simulation.get_holder("state_code_str")
        if "state_code_str" in simulation.tax_benefit_system.variables
        else None
    )
    cf_holder = (
        simulation.get_holder("county_fips")
        if "county_fips" in simulation.tax_benefit_system.variables
        else None
    )
    place_holder = (
        simulation.get_holder("place_fips")
        if "place_fips" in simulation.tax_benefit_system.variables
        else None
    )
    zip_holder = (
        simulation.get_holder("zip_code")
        if "zip_code" in simulation.tax_benefit_system.variables
        else None
    )
    zip3_holder = (
        simulation.get_holder("three_digit_zip_code")
        if "three_digit_zip_code" in simulation.tax_benefit_system.variables
        else None
    )
    zcta_holder = (
        simulation.get_holder("zcta")
        if "zcta" in simulation.tax_benefit_system.variables
        else None
    )
    in_nyc_holder = (
        simulation.get_holder("in_nyc")
        if "in_nyc" in simulation.tax_benefit_system.variables
        else None
    )
    in_yonkers_holder = (
        simulation.get_holder("in_yonkers")
        if "in_yonkers" in simulation.tax_benefit_system.variables
        else None
    )
    flag_holders = {
        fv: simulation.get_holder(fv)
        for fv in GEOGRAPHY_CONSTRAINT_VARIABLES
        if fv in simulation.tax_benefit_system.variables
        and simulation.tax_benefit_system.variables[fv].value_type is bool
    }
    _NYC_COUNTIES = frozenset({"36005", "36047", "36061", "36081", "36085"})

    inferred_slots: dict[str, set[int]] = dict(
        getattr(simulation, "_inferred_geo_slots", None) or {}
    )
    raw_explicit_moves = (
        preserve_explicit_moves
        if preserve_explicit_moves is not None
        else (getattr(simulation, "_explicit_move_slots", None) or {})
    )
    explicit_move_slots: dict[str, set[int]] = {
        k: set(v) for k, v in raw_explicit_moves.items() if v
    }
    raw_ds_inherited_outlying = (
        getattr(simulation, "_inherited_outlying_substate_slots", None) or {}
    )
    ds_inherited_outlying_slots: dict[str, set[int]] = {
        k: set(v) for k, v in raw_ds_inherited_outlying.items() if v
    }
    raw_ds_constraints = (
        preserve_dataset_constraints if preserve_dataset_constraints is not None else {}
    )
    dataset_year_geo_constraints: dict[str, dict[int, dict[str, Any]]] = {
        k: {int(rk): dict(rv) for rk, rv in v.items() if rv}
        for k, v in raw_ds_constraints.items()
        if v
    }
    dataset_coarse_slots: dict[str, set[int]] = {}
    dataset_coarse_constraints: dict[str, dict[int, dict[str, Any]]] = {}
    prev_coarse_by_hh: list[bool] = [False] * n_hh

    for p in all_periods:
        coarse_rows_y: set[int] = set()
        fine_rows_y: set[int] = set()
        bg_arr = bg_holder.get_array(p)
        had_unknown_bg = False
        bg_had_non_canonical = False
        if bg_arr is not None:
            cur_bg_strs = []
            for v in np.asarray(bg_arr).tolist()[:n_hh]:
                if isinstance(v, (int, np.integer)) and not isinstance(v, bool):
                    iv = int(v)
                    if iv < 0:
                        raise GeographyConflictError(
                            f"Unknown or invalid block_geoid={v!r} in dataset."
                        )
                    s = str(iv).zfill(15) if iv > 0 else ""
                    bg_had_non_canonical = True
                elif isinstance(v, (float, np.floating)):
                    if not np.isfinite(v):
                        s = ""
                        bg_had_non_canonical = True
                    elif float(v).is_integer():
                        iv = int(v)
                        if iv < 0:
                            raise GeographyConflictError(
                                f"Unknown or invalid block_geoid={v!r} in dataset."
                            )
                        s = str(iv).zfill(15) if iv > 0 else ""
                        bg_had_non_canonical = True
                    else:
                        raise GeographyConflictError(
                            f"Unknown or invalid block_geoid={v!r} in dataset."
                        )
                else:
                    s = _clean_geo_str(v)
                    if s.upper() == "UNKNOWN":
                        had_unknown_bg = True
                        bg_had_non_canonical = True
                        s = ""
                    elif not isinstance(v, str) or v != s:
                        bg_had_non_canonical = True
                cur_bg_strs.append(s)
        else:
            cur_bg_strs = [""] * n_hh

        sf_arr = sf_holder.get_array(p) if sf_holder is not None else None
        explicit_sf: list[int | None] = [None] * n_hh
        explicit_sf_cols: list[set[str]] = [set() for _ in range(n_hh)]
        explicit_mil_cols: list[set[str]] = [set() for _ in range(n_hh)]
        raw_explicit_sf_all: list[set[tuple[str, int]]] = [set() for _ in range(n_hh)]
        cur_stale_sf: list[set[tuple[str, int]]] = [set() for _ in range(n_hh)]
        cur_stale_mil: list[set[tuple[str, str]]] = [set() for _ in range(n_hh)]
        explicit_mil_code: list[str] = [""] * n_hh
        if sf_arr is not None:
            for i, v in enumerate(np.asarray(sf_arr).tolist()[:n_hh]):
                try:
                    iv = int(v)
                    if iv > 0:
                        raw_explicit_sf_all[i].add(("state_fips", iv))
                        if cur_bg_strs[i]:
                            if (
                                len(cur_bg_strs[i]) >= 2
                                and cur_bg_strs[i][:2].isdigit()
                                and int(cur_bg_strs[i][:2]) != iv
                            ):
                                cur_stale_sf[i].add(("state_fips", iv))
                                continue
                        elif (
                            prev_bg_by_hh[i]
                            or prev_sf_by_hh[i] > 0
                            or bool(prev_mil_code_by_hh[i])
                        ) and ("state_fips", iv) in prev_stale_sf_by_hh[i]:
                            cur_stale_sf[i].add(("state_fips", iv))
                            continue
                        explicit_sf[i] = iv
                        explicit_sf_cols[i].add("state_fips")
                except (TypeError, ValueError):
                    pass
        for state_alias in ("state_code", "state_name", "state_code_str"):
            if state_alias not in simulation.tax_benefit_system.variables:
                continue
            sa_arr = simulation.get_holder(state_alias).get_array(p)
            if sa_arr is None:
                continue
            sa_vals = (
                sa_arr.decode_to_str().tolist()
                if hasattr(sa_arr, "decode_to_str")
                else np.asarray(sa_arr).tolist()
            )
            null_sa_rows = (
                getattr(simulation, "_dataset_null_enum_rows", None) or {}
            ).get((state_alias, str(p.start.year)), ())
            for i, v in enumerate(sa_vals[:n_hh]):
                if v is None or i in null_sa_rows:
                    continue
                code_s = (
                    (v.decode("utf-8") if isinstance(v, bytes) else str(v))
                    .strip()
                    .upper()
                )
                if not code_s or code_s == "UNKNOWN":
                    continue
                if code_s in MILITARY_POSTAL_STATE_NAMES:
                    mil_mapped = MILITARY_POSTAL_STATE_NAMES[code_s]
                    if cur_bg_strs[i]:
                        cur_stale_mil[i].add((state_alias, mil_mapped))
                        continue
                    if (
                        prev_bg_by_hh[i]
                        or prev_sf_by_hh[i] > 0
                        or bool(prev_mil_code_by_hh[i])
                    ) and (state_alias, mil_mapped) in prev_stale_mil_by_hh[i]:
                        cur_stale_mil[i].add((state_alias, mil_mapped))
                        continue
                    if explicit_mil_code[i] and explicit_mil_code[i] != mil_mapped:
                        raise GeographyConflictError(
                            f"Conflicting dataset state aliases: {explicit_mil_code[i]!r} "
                            f"and {state_alias}={code_s!r}."
                        )
                    if explicit_sf[i] is not None and explicit_sf[i] > 0:
                        raise GeographyConflictError(
                            f"Conflicting dataset state aliases: state_fips={explicit_sf[i]} "
                            f"and {state_alias}={code_s!r}."
                        )
                    explicit_mil_code[i] = mil_mapped
                    explicit_mil_cols[i].add(state_alias)
                    continue
                code_canon = _canon_state_code_for_scoping(code_s)
                sf_mapped = STATE_CODE_TO_FIPS.get(
                    code_canon
                ) or STATE_FULL_NAME_TO_FIPS.get(code_canon)
                if sf_mapped is not None:
                    raw_explicit_sf_all[i].add((state_alias, sf_mapped))
                    if cur_bg_strs[i]:
                        if (
                            len(cur_bg_strs[i]) >= 2
                            and cur_bg_strs[i][:2].isdigit()
                            and int(cur_bg_strs[i][:2]) != sf_mapped
                        ):
                            cur_stale_sf[i].add((state_alias, sf_mapped))
                            continue
                    elif (
                        prev_bg_by_hh[i]
                        or prev_sf_by_hh[i] > 0
                        or bool(prev_mil_code_by_hh[i])
                    ) and (state_alias, sf_mapped) in prev_stale_sf_by_hh[i]:
                        cur_stale_sf[i].add((state_alias, sf_mapped))
                        continue
                    else:
                        if explicit_mil_code[i]:
                            raise GeographyConflictError(
                                f"Conflicting dataset state aliases: {explicit_mil_code[i]!r} "
                                f"and {state_alias}={code_s!r}."
                            )
                        if explicit_sf[i] is not None and explicit_sf[i] != sf_mapped:
                            raise GeographyConflictError(
                                f"Conflicting dataset state aliases: state_fips={explicit_sf[i]} "
                                f"and {state_alias}={code_s!r} (state_fips={sf_mapped})."
                            )
                    explicit_sf[i] = sf_mapped
                    explicit_sf_cols[i].add(state_alias)

        def _qualify_cf_for_alias(
            raw_cf_i: str, sf_i: int | None, alias_cf: str = ""
        ) -> str:
            if len(raw_cf_i) == 5 and raw_cf_i.isascii() and raw_cf_i.isdigit():
                return raw_cf_i
            if (
                1 <= len(raw_cf_i) <= 3
                and raw_cf_i.isascii()
                and raw_cf_i.isdigit()
                and int(raw_cf_i) > 0
            ):
                eff_sf = sf_i
                if (
                    eff_sf is None
                    and len(alias_cf) == 5
                    and alias_cf[:2].isascii()
                    and alias_cf[:2].isdigit()
                ):
                    eff_sf = int(alias_cf[:2])
                if eff_sf is not None and 1 <= eff_sf <= 99:
                    return f"{eff_sf:02d}{int(raw_cf_i):03d}"
            return ""

        def _cf_conflicts_with_alias(
            raw_cf_i: str, sf_i: int | None, alias_cf: str
        ) -> bool:
            if not raw_cf_i or not alias_cf:
                return False
            cand5 = _qualify_cf_for_alias(raw_cf_i, sf_i, alias_cf)
            if cand5 in CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS:
                # Allow CT 2022 planning-region + 2020 legacy county intersections;
                # spine validation verifies whether the pair actually overlaps.
                c_idx = fips_to_county_idx.get(alias_cf)
                if c_idx is not None:
                    from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
                        County,
                    )

                    try:
                        _resolve_ds_cached(
                            {
                                "county_fips": cand5,
                                "county": County._member_names_[c_idx],
                            }
                        )
                        return False
                    except GeographyConflictError:
                        return True
            if cand5:
                return cand5 != alias_cf
            if (
                1 <= len(raw_cf_i) <= 3
                and raw_cf_i.isascii()
                and raw_cf_i.isdigit()
                and int(raw_cf_i) > 0
            ):
                return f"{int(raw_cf_i):03d}" != alias_cf[2:]
            return False

        cf_arr = cf_holder.get_array(p) if cf_holder is not None else None
        explicit_cf_raw: list[str] = [""] * n_hh
        explicit_county_alias_name: list[str] = [""] * n_hh
        explicit_county_alias_fips: list[str] = [""] * n_hh
        if cf_arr is not None:
            for i, v in enumerate(np.asarray(cf_arr).tolist()[:n_hh]):
                explicit_cf_raw[i] = _clean_county_fips_cell(v)
        if "county" in simulation.tax_benefit_system.variables:
            c_arr = simulation.get_holder("county").get_array(p)
            if c_arr is not None:
                from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
                    County,
                )

                c_fips_arr = county_enum_to_fips(np.asarray(c_arr))
                for i, cf_v in enumerate(c_fips_arr.tolist()[:n_hh]):
                    if cf_v:
                        cf_v_s = str(cf_v)
                        if not cur_bg_strs[i] and _cf_conflicts_with_alias(
                            explicit_cf_raw[i], explicit_sf[i], cf_v_s
                        ):
                            raise GeographyConflictError(
                                f"Conflicting dataset county aliases: county_fips={explicit_cf_raw[i]!r} "
                                f"and county={cf_v_s!r}."
                            )
                        cand5_i = _qualify_cf_for_alias(
                            explicit_cf_raw[i], explicit_sf[i], cf_v_s
                        )
                        if cand5_i in CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS:
                            explicit_cf_raw[i] = cand5_i
                            c_idx = fips_to_county_idx.get(cf_v_s)
                            if c_idx is not None:
                                explicit_county_alias_name[i] = County._member_names_[
                                    c_idx
                                ]
                                explicit_county_alias_fips[i] = cf_v_s
                        elif not explicit_cf_raw[i] or len(explicit_cf_raw[i]) < 5:
                            explicit_cf_raw[i] = cf_v_s
        if "county_str" in simulation.tax_benefit_system.variables:
            cs_arr = simulation.get_holder("county_str").get_array(p)
            if cs_arr is not None:
                from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
                    County,
                )

                name_to_fips, value_to_fips, _ = _county_lookup_tables()
                for i, raw_cs in enumerate(np.asarray(cs_arr).tolist()[:n_hh]):
                    if raw_cs is None:
                        continue
                    cs_s = (
                        (
                            raw_cs.decode("utf-8")
                            if isinstance(raw_cs, bytes)
                            else str(raw_cs)
                        )
                        .strip()
                        .upper()
                    )
                    cf_v = name_to_fips.get(cs_s) or value_to_fips.get(cs_s)
                    if cf_v:
                        cf_v_s = str(cf_v)
                        if not cur_bg_strs[i]:
                            if (
                                explicit_county_alias_fips[i]
                                and explicit_county_alias_fips[i] != cf_v_s
                            ):
                                raise GeographyConflictError(
                                    f"Conflicting dataset county aliases: "
                                    f"county={explicit_county_alias_name[i]!r} "
                                    f"and county_str={cs_s!r}."
                                )
                            if _cf_conflicts_with_alias(
                                explicit_cf_raw[i], explicit_sf[i], cf_v_s
                            ):
                                raise GeographyConflictError(
                                    f"Conflicting dataset county aliases: county_fips={explicit_cf_raw[i]!r} "
                                    f"and county_str={cs_s!r}."
                                )
                        cand5_i = _qualify_cf_for_alias(
                            explicit_cf_raw[i], explicit_sf[i], cf_v_s
                        )
                        if cand5_i in CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS:
                            explicit_cf_raw[i] = cand5_i
                            c_idx = fips_to_county_idx.get(cf_v_s)
                            if c_idx is not None:
                                explicit_county_alias_name[i] = County._member_names_[
                                    c_idx
                                ]
                                explicit_county_alias_fips[i] = cf_v_s
                        elif not explicit_cf_raw[i] or len(explicit_cf_raw[i]) < 5:
                            explicit_cf_raw[i] = cf_v_s

        place_arr = place_holder.get_array(p) if place_holder is not None else None
        explicit_place_raw: list[str] = [""] * n_hh
        if place_arr is not None:
            for i, v in enumerate(np.asarray(place_arr).tolist()[:n_hh]):
                s = _normalize_integral_str_cell(v)
                if s and set(s) != {"0"}:
                    explicit_place_raw[i] = s

        explicit_zip_raw: list[str] = [""] * n_hh
        if zip_holder is not None:
            z_arr = zip_holder.get_array(p)
            if z_arr is not None:
                for i, v in enumerate(np.asarray(z_arr).tolist()[:n_hh]):
                    norm_z = _normalize_zip5_cell(v)
                    if norm_z:
                        explicit_zip_raw[i] = norm_z

        explicit_zcta_raw: list[str] = [""] * n_hh
        if zcta_holder is not None:
            zc_arr = zcta_holder.get_array(p)
            if zc_arr is not None:
                for i, v in enumerate(np.asarray(zc_arr).tolist()[:n_hh]):
                    norm_zc = _normalize_zip5_cell(v)
                    if norm_zc:
                        explicit_zcta_raw[i] = norm_zc

        zip3_arr = zip3_holder.get_array(p) if zip3_holder is not None else None
        explicit_zip3_raw: list[str] = [""] * n_hh
        if zip3_arr is not None:
            for i, v in enumerate(np.asarray(zip3_arr).tolist()[:n_hh]):
                z3s = _normalize_integral_str_cell(v)
                if z3s and z3s.isascii() and z3s.isdigit() and 1 <= int(z3s) <= 999:
                    explicit_zip3_raw[i] = z3s.zfill(3)

        explicit_tract_raw: list[str] = [""] * n_hh
        tract_arr = tract_holder.get_array(p) if tract_holder is not None else None
        if tract_arr is not None:
            for i, v in enumerate(np.asarray(tract_arr).tolist()[:n_hh]):
                ts = _normalize_integral_str_cell(v)
                if ts and ts.isascii() and ts.isdigit():
                    if len(ts) == 10:
                        ts = ts.zfill(11)
                    if len(ts) == 11:
                        explicit_tract_raw[i] = ts

        explicit_districts_raw: list[dict[str, Any]] = [{} for _ in range(n_hh)]
        for dv_name, dv_holder in extra_district_holders.items():
            dv_arr = dv_holder.get_array(p)
            if dv_arr is None:
                continue
            for i, v in enumerate(np.asarray(dv_arr).tolist()[:n_hh]):
                ds_val = _normalize_integral_str_cell(v)
                if not ds_val or set(ds_val) == {"0"}:
                    continue
                if dv_name == "congressional_district_geoid":
                    if ds_val.isascii() and ds_val.isdigit() and int(ds_val) > 0:
                        explicit_districts_raw[i][dv_name] = int(ds_val)
                else:
                    explicit_districts_raw[i][dv_name] = ds_val

        y_str_early = _period_to_year_str(p) or str(p)
        null_flag_rows_map = getattr(simulation, "_dataset_null_flag_rows", None) or {}
        explicit_flags_raw: list[dict[str, bool]] = [{} for _ in range(n_hh)]
        explicit_true_flags_raw: list[dict[str, bool]] = [{} for _ in range(n_hh)]
        cur_stale_flags: list[set[tuple[str, bool]]] = [set() for _ in range(n_hh)]
        for fv_name, fv_holder in flag_holders.items():
            fv_arr = fv_holder.get_array(p)
            if fv_arr is None:
                continue
            null_rows_f = null_flag_rows_map.get((y_str_early, fv_name), ())
            for i, fv_val in enumerate(np.asarray(fv_arr).tolist()[:n_hh]):
                if fv_val is None or i in null_rows_f:
                    continue
                explicit_flags_raw[i][fv_name] = bool(fv_val)
        for i in range(n_hh):
            if not explicit_flags_raw[i]:
                continue
            if cur_bg_strs[i]:
                for fk, fval in list(explicit_flags_raw[i].items()):
                    try:
                        _resolve_ds_cached({"block_geoid": cur_bg_strs[i], fk: fval})
                    except GeographyConflictError:
                        cur_stale_flags[i].add((fk, fval))
                        explicit_flags_raw[i].pop(fk, None)
            elif (
                prev_bg_by_hh[i] or prev_sf_by_hh[i] > 0 or bool(prev_mil_code_by_hh[i])
            ) and prev_stale_flags_by_hh[i]:
                for fk, fval in list(explicit_flags_raw[i].items()):
                    if (fk, fval) in prev_stale_flags_by_hh[i]:
                        cur_stale_flags[i].add((fk, fval))
                        explicit_flags_raw[i].pop(fk, None)
            explicit_true_flags_raw[i] = {
                fk: True for fk, fval in explicit_flags_raw[i].items() if fval
            }

        y_str = _period_to_year_str(p) or str(p)
        barred_at_y = (preserve_barriers or {}).get(y_str, set())
        effective_bg = list(cur_bg_strs)
        carried_any = had_unknown_bg
        moved_resolved_any = False
        cleared_territory_bg = False
        unanchored_moved_rows: set[int] = set()
        # Symmetric same-period validation for territory / Armed Forces conflicts
        # (e.g. NY + Guam ZIP 96910, GU + Manhattan county 36061, GU + Manhattan tract,
        # AE + NY). Skip rows that already carry an authoritative explicit block_geoid.
        for i in range(n_hh):
            if effective_bg[i]:
                continue
            cf_s_v = explicit_cf_raw[i]
            cf_sf_v = (
                int(cf_s_v[:2])
                if len(cf_s_v) == 5 and cf_s_v.isascii() and cf_s_v.isdigit()
                else None
            )
            tract_s_v = explicit_tract_raw[i]
            tract_sf_v = (
                int(tract_s_v[:2])
                if len(tract_s_v) == 11 and tract_s_v.isascii() and tract_s_v.isdigit()
                else None
            )
            zip_s_v = explicit_zip_raw[i]
            zcta_s_v = explicit_zcta_raw[i]
            zip3_s_v = explicit_zip3_raw[i]
            zip_terr_sf_v = (
                _territory_state_for_zip(int(zip_s_v))
                if zip_s_v and zip_s_v.isdigit()
                else None
            )
            zip_mil_v = (
                _military_state_for_zip(int(zip_s_v))
                if zip_s_v and zip_s_v.isdigit()
                else None
            )
            zcta_terr_sf_v = (
                _territory_state_for_zip(int(zcta_s_v))
                if zcta_s_v and zcta_s_v.isdigit()
                else None
            )
            zcta_mil_v = (
                _military_state_for_zip(int(zcta_s_v))
                if zcta_s_v and zcta_s_v.isdigit()
                else None
            )
            zip3_terr_sf_v = (
                _exclusive_territory_state_for_zip3(int(zip3_s_v))
                if zip3_s_v and zip3_s_v.isdigit()
                else None
            )
            zip3_mil_v = (
                _military_state_for_zip3(int(zip3_s_v))
                if zip3_s_v and zip3_s_v.isdigit()
                else None
            )
            if (
                explicit_sf[i] is not None
                and explicit_sf[i] > 0
                and cf_sf_v is not None
                and explicit_sf[i] != cf_sf_v
            ):
                raise GeographyConflictError(
                    f"Conflicting dataset geography: state_fips={explicit_sf[i]} "
                    f"and county_fips={cf_s_v!r}."
                )
            if (
                explicit_sf[i] is not None
                and explicit_sf[i] > 0
                and tract_sf_v is not None
                and explicit_sf[i] != tract_sf_v
            ):
                raise GeographyConflictError(
                    f"Conflicting dataset geography: state_fips={explicit_sf[i]} "
                    f"and tract_geoid={tract_s_v!r}."
                )
            if cf_sf_v is not None and tract_sf_v is not None and cf_sf_v != tract_sf_v:
                raise GeographyConflictError(
                    f"Conflicting dataset geography: county_fips={cf_s_v!r} "
                    f"and tract_geoid={tract_s_v!r}."
                )
            if zip_s_v and (
                (prev_bg_by_hh[i] and zip_s_v == prev_explicit_zip_by_hh[i])
                or (
                    zip_s_v == prev_stale_zip_by_hh[i]
                    and not (
                        (zip_terr_sf_v is not None and explicit_sf[i] == zip_terr_sf_v)
                        or (zip_mil_v is not None and explicit_mil_code[i] == zip_mil_v)
                    )
                )
            ):
                zip_terr_sf_v = None
                zip_mil_v = None
            if zcta_s_v and (
                (prev_bg_by_hh[i] and zcta_s_v == prev_explicit_zcta_by_hh[i])
                or (
                    zcta_s_v == prev_stale_zcta_by_hh[i]
                    and not (
                        (
                            zcta_terr_sf_v is not None
                            and explicit_sf[i] == zcta_terr_sf_v
                        )
                        or (
                            zcta_mil_v is not None
                            and explicit_mil_code[i] == zcta_mil_v
                        )
                    )
                )
            ):
                zcta_terr_sf_v = None
                zcta_mil_v = None
            if zip3_s_v and (
                (prev_bg_by_hh[i] and zip3_s_v == prev_explicit_zip3_by_hh[i])
                or (
                    zip3_s_v == prev_stale_zip3_by_hh[i]
                    and not (
                        (
                            zip3_terr_sf_v is not None
                            and explicit_sf[i] == zip3_terr_sf_v
                        )
                        or (
                            zip3_mil_v is not None
                            and explicit_mil_code[i] == zip3_mil_v
                        )
                    )
                )
            ):
                zip3_terr_sf_v = None
                zip3_mil_v = None
            for p_label, p_val, p_terr_sf, p_mil, prev_p_val, stale_p_val in (
                (
                    "zip_code",
                    zip_s_v,
                    zip_terr_sf_v,
                    zip_mil_v,
                    prev_explicit_zip_by_hh[i],
                    prev_stale_zip_by_hh[i],
                ),
                (
                    "zcta",
                    zcta_s_v,
                    zcta_terr_sf_v,
                    zcta_mil_v,
                    prev_explicit_zcta_by_hh[i],
                    prev_stale_zcta_by_hh[i],
                ),
                (
                    "three_digit_zip_code",
                    zip3_s_v,
                    zip3_terr_sf_v,
                    zip3_mil_v,
                    prev_explicit_zip3_by_hh[i],
                    prev_stale_zip3_by_hh[i],
                ),
            ):
                if p_val and (
                    (prev_bg_by_hh[i] and p_val == prev_p_val) or p_val == stale_p_val
                ):
                    continue
                if (
                    p_terr_sf is not None
                    and explicit_sf[i] is not None
                    and explicit_sf[i] != p_terr_sf
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset territory geography: state_fips={explicit_sf[i]} "
                        f"and {p_label}={p_val!r}."
                    )
                if (
                    p_terr_sf is not None
                    and cf_sf_v is not None
                    and cf_sf_v != p_terr_sf
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset territory geography: county_fips={cf_s_v!r} "
                        f"and {p_label}={p_val!r}."
                    )
                if (
                    p_terr_sf is not None
                    and tract_sf_v is not None
                    and tract_sf_v != p_terr_sf
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset territory geography: tract_geoid={tract_s_v!r} "
                        f"and {p_label}={p_val!r}."
                    )
                if p_mil and (
                    explicit_sf[i] is not None
                    or bool(cf_s_v)
                    or tract_sf_v is not None
                    or bool(explicit_place_raw[i])
                    or bool(explicit_true_flags_raw[i])
                    or zip_terr_sf_v is not None
                    or zcta_terr_sf_v is not None
                    or zip3_terr_sf_v is not None
                    or bool(explicit_districts_raw[i])
                    or (explicit_mil_code[i] and explicit_mil_code[i] != p_mil)
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset Armed Forces geography: {p_label}={p_val!r} "
                        "conflicts with supplied state/county/district constraint."
                    )
                if (
                    p_label != "three_digit_zip_code"
                    and explicit_sf[i] in OUTLYING_TERRITORY_STATE_FIPS
                    and p_val
                    and p_terr_sf != explicit_sf[i]
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset territory geography: {p_label}={p_val!r} does not "
                        f"belong to {STATE_FIPS_TO_CODE.get(explicit_sf[i])!r}."
                    )
                if (
                    p_label != "three_digit_zip_code"
                    and cf_sf_v in OUTLYING_TERRITORY_STATE_FIPS
                    and p_val
                    and p_terr_sf != cf_sf_v
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset territory geography: {p_label}={p_val!r} does not "
                        f"belong to {STATE_FIPS_TO_CODE.get(cf_sf_v)!r}."
                    )
            if (
                zip_terr_sf_v is not None
                and zcta_terr_sf_v is not None
                and zip_terr_sf_v != zcta_terr_sf_v
            ):
                raise GeographyConflictError(
                    f"Conflicting dataset territory geography: zip_code={zip_s_v!r} "
                    f"and zcta={zcta_s_v!r}."
                )
            if explicit_mil_code[i] and (
                explicit_sf[i] is not None
                or cf_sf_v is not None
                or tract_sf_v is not None
                or bool(explicit_place_raw[i])
                or bool(explicit_true_flags_raw[i])
                or zip_terr_sf_v is not None
                or zcta_terr_sf_v is not None
                or zip3_terr_sf_v is not None
                or bool(explicit_districts_raw[i])
            ):
                raise GeographyConflictError(
                    f"Conflicting dataset Armed Forces geography: {explicit_mil_code[i]!r} "
                    "cannot be paired with a state/county/territory/district constraint."
                )
            terr_sf_row = (
                explicit_sf[i]
                if explicit_sf[i] in OUTLYING_TERRITORY_STATE_FIPS
                else (
                    cf_sf_v
                    if cf_sf_v in OUTLYING_TERRITORY_STATE_FIPS
                    else (
                        zip_terr_sf_v
                        if zip_terr_sf_v in OUTLYING_TERRITORY_STATE_FIPS
                        else (
                            zcta_terr_sf_v
                            if zcta_terr_sf_v in OUTLYING_TERRITORY_STATE_FIPS
                            else zip3_terr_sf_v
                        )
                    )
                )
            )
            if terr_sf_row in OUTLYING_TERRITORY_STATE_FIPS and (
                explicit_districts_raw[i]
                or explicit_place_raw[i]
                or explicit_true_flags_raw[i]
                or tract_s_v
            ):
                if explicit_districts_raw[i]:
                    dk, dv = next(iter(explicit_districts_raw[i].items()))
                elif explicit_true_flags_raw[i]:
                    dk, dv = next(iter(explicit_true_flags_raw[i].items()))
                elif explicit_place_raw[i]:
                    dk, dv = "place_fips", explicit_place_raw[i]
                else:
                    dk, dv = "tract_geoid", tract_s_v
                raise GeographyConflictError(
                    f"Conflicting dataset territory geography: "
                    f"state_fips={terr_sf_row} ({STATE_FIPS_TO_CODE.get(terr_sf_row)!r}) "
                    f"cannot be paired with {dk}={dv!r}."
                )
        cleared_stale_zip_rows: set[int] = set()
        cleared_stale_zcta_rows: set[int] = set()
        cleared_stale_zip3_rows: set[int] = set()
        for i in range(n_hh):
            if i in barred_at_y and not effective_bg[i]:
                prev_bg_by_hh[i] = ""
                cleared_territory_bg = True
                continue
            if not effective_bg[i] and prev_bg_by_hh[i]:
                prev_bg = prev_bg_by_hh[i]
                prev_sf = int(prev_bg[:2])
                prev_cf = prev_bg[:5]
                cf_s = explicit_cf_raw[i]
                cf_sf = (
                    int(cf_s[:2])
                    if len(cf_s) == 5 and cf_s.isascii() and cf_s.isdigit()
                    else None
                )
                zip_s = explicit_zip_raw[i]
                zcta_s = explicit_zcta_raw[i]
                zip3_s = explicit_zip3_raw[i]
                stale_zip_repeated = bool(
                    zip_s
                    and prev_explicit_zip_by_hh[i]
                    and zip_s == prev_explicit_zip_by_hh[i]
                    and zip_s != prev_zip_by_hh[i]
                )
                stale_zcta_repeated = bool(
                    zcta_s
                    and prev_explicit_zcta_by_hh[i]
                    and zcta_s == prev_explicit_zcta_by_hh[i]
                    and zcta_s != prev_zip_by_hh[i]
                )
                stale_zip3_repeated = bool(
                    zip3_s
                    and prev_explicit_zip3_by_hh[i]
                    and zip3_s == prev_explicit_zip3_by_hh[i]
                    and zip3_s != prev_zip3_by_hh[i]
                )
                eff_zip_s = "" if stale_zip_repeated else zip_s
                eff_zcta_s = "" if stale_zcta_repeated else zcta_s
                eff_zip3_s = "" if stale_zip3_repeated else zip3_s
                dist_c = explicit_districts_raw[i]
                if len(cf_s) == 5 and cf_s.isascii() and cf_s.isdigit():
                    norm_explicit_cf = cf_s
                elif (
                    1 <= len(cf_s) <= 3
                    and cf_s.isascii()
                    and cf_s.isdigit()
                    and int(cf_s) > 0
                ):
                    other_c_row: dict[str, Any] = {}
                    if explicit_sf[i] is not None:
                        other_c_row["state_fips"] = explicit_sf[i]
                    if explicit_place_raw[i]:
                        other_c_row["place_fips"] = explicit_place_raw[i]
                    if explicit_tract_raw[i]:
                        other_c_row["tract_geoid"] = explicit_tract_raw[i]
                    if eff_zip_s:
                        other_c_row["zip_code"] = eff_zip_s
                    if eff_zcta_s:
                        other_c_row["zcta"] = eff_zcta_s
                    if eff_zip3_s:
                        other_c_row["three_digit_zip_code"] = eff_zip3_s
                    if dist_c:
                        other_c_row.update(dist_c)
                    if explicit_flags_raw[i]:
                        other_c_row.update(explicit_flags_raw[i])
                    norm_explicit_cf = _expand_short_county_for_constraints(
                        cf_s,
                        other_c_row,
                        fallback_sf=explicit_sf[i] or prev_sf,
                    )
                else:
                    norm_explicit_cf = ""
                zip_terr_sf = (
                    _territory_state_for_zip(int(eff_zip_s))
                    if eff_zip_s and eff_zip_s.isdigit()
                    else None
                )
                zip_mil_code = (
                    _military_state_for_zip(int(eff_zip_s))
                    if eff_zip_s and eff_zip_s.isdigit()
                    else None
                )
                zcta_terr_sf = (
                    _territory_state_for_zip(int(eff_zcta_s))
                    if eff_zcta_s and eff_zcta_s.isdigit()
                    else None
                )
                zcta_mil_code = (
                    _military_state_for_zip(int(eff_zcta_s))
                    if eff_zcta_s and eff_zcta_s.isdigit()
                    else None
                )
                zip3_terr_sf = (
                    _exclusive_territory_state_for_zip3(int(eff_zip3_s))
                    if eff_zip3_s and eff_zip3_s.isdigit()
                    else None
                )
                zip3_mil_code = (
                    _military_state_for_zip3(int(eff_zip3_s))
                    if eff_zip3_s and eff_zip3_s.isdigit()
                    else None
                )
                place_s = explicit_place_raw[i]
                place_disagrees = False
                if place_s:
                    norm_place = (
                        place_s[2:]
                        if len(place_s) == 7
                        and place_s.isdigit()
                        and int(place_s[:2]) == prev_sf
                        else (
                            place_s.zfill(5)
                            if place_s.isdigit() and 1 <= len(place_s) <= 5
                            else place_s
                        )
                    )
                    if (
                        len(place_s) == 7
                        and place_s.isdigit()
                        and int(place_s[:2]) != prev_sf
                    ):
                        place_disagrees = True
                    else:
                        prev_pl = prev_place_by_hh[i]
                        if len(prev_pl) == 7 and prev_pl.isdigit():
                            prev_pl = prev_pl[2:]
                        if norm_place != prev_pl:
                            place_disagrees = True
                stale_state_repeated = (
                    explicit_sf[i] is not None
                    and explicit_sf[i] != prev_sf
                    and bool(explicit_sf_cols[i])
                    and all(
                        (sc, explicit_sf[i]) in prev_explicit_sf_by_hh[i]
                        for sc in explicit_sf_cols[i]
                    )
                )
                stale_mil_repeated = (
                    bool(explicit_mil_code[i])
                    and bool(explicit_mil_cols[i])
                    and all(
                        (sc, explicit_mil_code[i]) in prev_stale_mil_by_hh[i]
                        for sc in explicit_mil_cols[i]
                    )
                )
                zip_zcta_mismatch = bool(
                    eff_zip_s and eff_zcta_s and eff_zip_s != eff_zcta_s
                )
                zip_moved = (
                    bool(eff_zip_s)
                    and eff_zip_s != prev_zip_by_hh[i]
                    and (
                        not prev_explicit_zip_by_hh[i]
                        or eff_zip_s != prev_explicit_zip_by_hh[i]
                    )
                )
                zcta_moved = zip_zcta_mismatch or (
                    bool(eff_zcta_s)
                    and eff_zcta_s != prev_zip_by_hh[i]
                    and (
                        not prev_explicit_zcta_by_hh[i]
                        or eff_zcta_s != prev_explicit_zcta_by_hh[i]
                    )
                )
                zip3_conflicts_zip = bool(
                    (eff_zip_s and eff_zip3_s and eff_zip_s[:3] != eff_zip3_s)
                    or (eff_zcta_s and eff_zip3_s and eff_zcta_s[:3] != eff_zip3_s)
                )
                zip3_moved = zip3_conflicts_zip or (
                    bool(eff_zip3_s)
                    and not eff_zip_s
                    and not eff_zcta_s
                    and eff_zip3_s != prev_zip3_by_hh[i]
                    and (
                        not prev_explicit_zip3_by_hh[i]
                        or eff_zip3_s != prev_explicit_zip3_by_hh[i]
                    )
                )
                tract_s = explicit_tract_raw[i]
                tract_moved = (
                    bool(tract_s)
                    and tract_s != prev_bg_by_hh[i][:11]
                    and (
                        not prev_explicit_tract_by_hh[i]
                        or tract_s != prev_explicit_tract_by_hh[i]
                    )
                )
                dist_moved = False
                if dist_c:
                    if not prev_explicit_districts_by_hh[i] or any(
                        prev_explicit_districts_by_hh[i].get(dk) != dv
                        for dk, dv in dist_c.items()
                    ):
                        try:
                            _resolve_ds_cached({"block_geoid": prev_bg, **dist_c})
                        except GeographyConflictError:
                            dist_moved = True
                flag_moved = False
                if explicit_flags_raw[i]:
                    try:
                        _resolve_ds_cached(
                            {"block_geoid": prev_bg, **explicit_flags_raw[i]}
                        )
                    except GeographyConflictError:
                        flag_moved = True
                county_alias_moved = bool(
                    explicit_county_alias_fips[i]
                    and explicit_county_alias_fips[i] != prev_cf
                    and (
                        not prev_explicit_county_alias_by_hh[i]
                        or explicit_county_alias_fips[i]
                        != prev_explicit_county_alias_by_hh[i]
                    )
                )
                cf_moved = (
                    bool(norm_explicit_cf)
                    and norm_explicit_cf != prev_cf
                    and norm_explicit_cf != prev_explicit_cf_by_hh[i]
                    and norm_explicit_cf != prev_explicit_county_alias_by_hh[i]
                )
                moved_to_territory = (
                    (
                        explicit_sf[i] in OUTLYING_TERRITORY_STATE_FIPS
                        and not stale_state_repeated
                    )
                    or (cf_sf in OUTLYING_TERRITORY_STATE_FIPS and cf_moved)
                    or (zip_terr_sf in OUTLYING_TERRITORY_STATE_FIPS and zip_moved)
                    or (zcta_terr_sf in OUTLYING_TERRITORY_STATE_FIPS and zcta_moved)
                    or (zip3_terr_sf in OUTLYING_TERRITORY_STATE_FIPS and zip3_moved)
                    or (bool(explicit_mil_code[i]) and not stale_mil_repeated)
                    or (bool(zip_mil_code) and zip_moved)
                    or (bool(zcta_mil_code) and zcta_moved)
                    or (bool(zip3_mil_code) and zip3_moved)
                )
                moved_away = (
                    (
                        explicit_sf[i] is not None
                        and explicit_sf[i] != prev_sf
                        and not stale_state_repeated
                    )
                    or cf_moved
                    or county_alias_moved
                    or (
                        bool(place_s)
                        and place_disagrees
                        and (
                            not prev_explicit_place_by_hh[i]
                            or place_s != prev_explicit_place_by_hh[i]
                        )
                    )
                    or tract_moved
                    or zip_moved
                    or zcta_moved
                    or zip3_moved
                    or dist_moved
                    or flag_moved
                )
                if moved_to_territory:
                    terr_move_c: dict[str, Any] = {}
                    if explicit_mil_code[i]:
                        terr_move_c["state_code"] = explicit_mil_code[i]
                    elif explicit_sf[i] is not None:
                        terr_move_c["state_fips"] = explicit_sf[i]
                    if norm_explicit_cf:
                        terr_move_c["county_fips"] = norm_explicit_cf
                    if place_s:
                        terr_move_c["place_fips"] = place_s
                    if tract_s:
                        terr_move_c["tract_geoid"] = tract_s
                    if eff_zip_s:
                        terr_move_c["zip_code"] = eff_zip_s
                    if eff_zcta_s:
                        terr_move_c["zcta"] = eff_zcta_s
                    if eff_zip3_s:
                        terr_move_c["three_digit_zip_code"] = eff_zip3_s
                    if dist_c:
                        terr_move_c.update(dist_c)
                    if explicit_flags_raw[i]:
                        terr_move_c.update(explicit_flags_raw[i])
                    if terr_move_c:
                        _resolve_ds_cached(terr_move_c)
                    if stale_zip_repeated:
                        explicit_zip_raw[i] = ""
                        cleared_stale_zip_rows.add(i)
                        prev_stale_zip_by_hh[i] = zip_s
                    if stale_zcta_repeated:
                        explicit_zcta_raw[i] = ""
                        cleared_stale_zcta_rows.add(i)
                        prev_stale_zcta_by_hh[i] = zcta_s
                    if stale_zip3_repeated:
                        explicit_zip3_raw[i] = ""
                        cleared_stale_zip3_rows.add(i)
                        prev_stale_zip3_by_hh[i] = zip3_s
                    prev_bg_by_hh[i] = ""
                    cleared_territory_bg = True
                    explicit_move_slots.setdefault(y_str, set()).add(i)
                elif moved_away:
                    move_constraints: dict[str, Any] = {}
                    if explicit_sf[i] is not None and not stale_state_repeated:
                        move_constraints["state_fips"] = explicit_sf[i]
                    if norm_explicit_cf:
                        move_constraints["county_fips"] = norm_explicit_cf
                    if explicit_county_alias_name[i]:
                        move_constraints["county"] = explicit_county_alias_name[i]
                    if place_s:
                        move_constraints["place_fips"] = place_s
                    if tract_s:
                        move_constraints["tract_geoid"] = tract_s
                    if eff_zip_s:
                        move_constraints["zip_code"] = eff_zip_s
                    if eff_zcta_s:
                        move_constraints["zcta"] = eff_zcta_s
                    if eff_zip3_s:
                        move_constraints["three_digit_zip_code"] = eff_zip3_s
                    if dist_c:
                        move_constraints.update(dist_c)
                    if explicit_flags_raw[i]:
                        move_constraints.update(explicit_flags_raw[i])
                    has_ct_pr_move = (
                        norm_explicit_cf in CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS
                    )
                    false_flag_rules_out_target_cf = False
                    if explicit_flags_raw[i] and any(
                        not v for v in explicit_flags_raw[i].values()
                    ):
                        target_sf_f = (
                            explicit_sf[i] if explicit_sf[i] is not None else prev_sf
                        )
                        if (
                            target_sf_f
                            and target_sf_f not in OUTLYING_TERRITORY_STATE_FIPS
                        ):
                            target_cf_f = norm_explicit_cf or (
                                prev_cf
                                if explicit_sf[i] is None or explicit_sf[i] == prev_sf
                                else _us_resolver().first_county_fips_for_state(
                                    target_sf_f
                                )
                            )
                            if target_cf_f:
                                try:
                                    _resolve_ds_cached(
                                        {
                                            "state_fips": target_sf_f,
                                            "county_fips": target_cf_f,
                                            **explicit_flags_raw[i],
                                        }
                                    )
                                except GeographyConflictError:
                                    false_flag_rules_out_target_cf = True
                    flag_only_subcounty_move = (
                        flag_moved
                        and not (
                            explicit_sf[i] is not None and explicit_sf[i] != prev_sf
                        )
                        and not (bool(norm_explicit_cf) and norm_explicit_cf != prev_cf)
                    ) or false_flag_rules_out_target_cf
                    has_subcounty_move = bool(
                        place_s
                        or tract_s
                        or eff_zip_s
                        or eff_zcta_s
                        or eff_zip3_s
                        or dist_c
                        or explicit_true_flags_raw[i]
                        or flag_only_subcounty_move
                        or has_ct_pr_move
                    )
                    move_cands: list[dict[str, Any]] = []
                    if (
                        has_subcounty_move
                        and explicit_sf[i] is None
                        and not norm_explicit_cf
                        and prev_sf > 0
                        and prev_sf not in OUTLYING_TERRITORY_STATE_FIPS
                    ):
                        if prev_cf and len(prev_cf) == 5 and prev_cf.isdigit():
                            move_cands.append(
                                {
                                    **move_constraints,
                                    "state_fips": prev_sf,
                                    "county_fips": prev_cf,
                                }
                            )
                        move_cands.append({**move_constraints, "state_fips": prev_sf})
                    move_cands.append(move_constraints)
                    moved_res = None
                    last_move_err: GeographyConflictError | None = None
                    for cand_m in move_cands:
                        try:
                            moved_res = _resolve_ds_cached(cand_m)
                            break
                        except GeographyConflictError as exc:
                            last_move_err = exc
                            continue
                    if moved_res is None and last_move_err is not None:
                        if (
                            has_subcounty_move
                            or explicit_sf[i] is not None
                            or bool(norm_explicit_cf)
                        ):
                            raise last_move_err
                        prev_bg_by_hh[i] = ""
                        cleared_territory_bg = True
                    elif moved_res is not None:
                        if stale_zip_repeated:
                            explicit_zip_raw[i] = ""
                            cleared_stale_zip_rows.add(i)
                            prev_stale_zip_by_hh[i] = zip_s
                        if stale_zcta_repeated:
                            explicit_zcta_raw[i] = ""
                            cleared_stale_zcta_rows.add(i)
                            prev_stale_zcta_by_hh[i] = zcta_s
                        if stale_zip3_repeated:
                            explicit_zip3_raw[i] = ""
                            cleared_stale_zip3_rows.add(i)
                            prev_stale_zip3_by_hh[i] = zip3_s
                        if has_subcounty_move and moved_res.block_geoid:
                            effective_bg[i] = moved_res.block_geoid
                            carried_any = True
                            moved_resolved_any = True
                            explicit_move_slots.setdefault(y_str, set()).add(i)
                            if is_coarse_us_geo_constraints(move_constraints):
                                coarse_rows_y.add(i)
                                dataset_coarse_constraints.setdefault(y_str, {})[i] = (
                                    dict(move_constraints)
                                )
                            else:
                                fine_rows_y.add(i)
                        else:
                            # State-only / county-only moves (e.g. Manhattan ->
                            # Westchester County without a place/ZIP/tract) and
                            # passthrough moves stay unanchored so they match
                            # single-year county/state dataset semantics without
                            # inventing sub-county residency (e.g. Yonkers).
                            prev_bg_by_hh[i] = ""
                            cleared_territory_bg = True
                            unanchored_moved_rows.add(i)
                            explicit_move_slots.setdefault(y_str, set()).add(i)
                            coarse_rows_y.add(i)
                else:
                    effective_bg[i] = prev_bg_by_hh[i]
                    inferred_slots.setdefault(y_str, set()).add(i)
                    carried_any = True
                    if not stale_state_repeated and not (
                        i in (preserve_inferred_only or {}).get(y_str, set())
                        and i not in dataset_year_geo_constraints.get(y_str, {})
                    ):
                        row_ds_c: dict[str, Any] = {}
                        if explicit_sf[i] is not None and explicit_sf[i] == prev_sf:
                            row_ds_c["state_fips"] = explicit_sf[i]
                        if norm_explicit_cf and norm_explicit_cf == prev_cf:
                            row_ds_c["county_fips"] = norm_explicit_cf
                        if place_s and not place_disagrees:
                            row_ds_c["place_fips"] = place_s
                        if tract_s and tract_s == prev_bg[:11]:
                            row_ds_c["tract_geoid"] = tract_s
                        if eff_zip_s:
                            row_ds_c["zip_code"] = eff_zip_s
                        if eff_zcta_s:
                            row_ds_c["zcta"] = eff_zcta_s
                        if eff_zip3_s:
                            row_ds_c["three_digit_zip_code"] = eff_zip3_s
                        if dist_c:
                            row_ds_c.update(dist_c)
                        if row_ds_c:
                            dataset_year_geo_constraints.setdefault(y_str, {})[i] = (
                                row_ds_c
                            )
                            if not is_coarse_us_geo_constraints(row_ds_c):
                                fine_rows_y.add(i)
            elif not effective_bg[i] and not prev_bg_by_hh[i]:
                _cf_probe_raw = explicit_cf_raw[i]
                _has_explicit_new_loc = (
                    (explicit_sf[i] is not None and explicit_sf[i] != prev_sf_by_hh[i])
                    or (
                        bool(explicit_mil_code[i])
                        and explicit_mil_code[i] != prev_mil_code_by_hh[i]
                    )
                    or bool(_cf_probe_raw)
                    or bool(explicit_county_alias_name[i])
                    or bool(explicit_tract_raw[i])
                    or bool(explicit_place_raw[i])
                    or bool(explicit_districts_raw[i])
                    or bool(explicit_true_flags_raw[i])
                )

                def _stale_postal_compat_with_new_loc(
                    postal_pairs: dict[str, str],
                ) -> bool:
                    if not _has_explicit_new_loc or not postal_pairs:
                        return False
                    for _pf, _pv in postal_pairs.items():
                        if not _pv.isdigit():
                            return False
                    if explicit_mil_code[i]:
                        eff_zip_chk = postal_pairs.get("zip_code") or (
                            explicit_zip_raw[i]
                            if explicit_zip_raw[i]
                            and explicit_zip_raw[i] != prev_stale_zip_by_hh[i]
                            else ""
                        )
                        eff_zip3_chk = postal_pairs.get("three_digit_zip_code") or (
                            explicit_zip3_raw[i]
                            if explicit_zip3_raw[i]
                            and explicit_zip3_raw[i] != prev_stale_zip3_by_hh[i]
                            else ""
                        )
                        for _pf, _pv in postal_pairs.items():
                            p_int = int(_pv)
                            if _pf == "three_digit_zip_code":
                                if (
                                    _military_state_for_zip3(p_int)
                                    != explicit_mil_code[i]
                                ):
                                    return False
                            elif _military_state_for_zip(p_int) != explicit_mil_code[i]:
                                return False
                        if (
                            eff_zip_chk
                            and eff_zip3_chk
                            and eff_zip_chk[:3] != eff_zip3_chk
                        ):
                            return False
                        return True
                    if explicit_sf[i] in OUTLYING_TERRITORY_STATE_FIPS:
                        eff_zip_chk = postal_pairs.get("zip_code") or (
                            explicit_zip_raw[i]
                            if explicit_zip_raw[i]
                            and explicit_zip_raw[i] != prev_stale_zip_by_hh[i]
                            else ""
                        )
                        eff_zip3_chk = postal_pairs.get("three_digit_zip_code") or (
                            explicit_zip3_raw[i]
                            if explicit_zip3_raw[i]
                            and explicit_zip3_raw[i] != prev_stale_zip3_by_hh[i]
                            else ""
                        )
                        for _pf, _pv in postal_pairs.items():
                            p_int = int(_pv)
                            if _pf == "zcta":
                                return False
                            if _pf == "three_digit_zip_code":
                                if p_int not in OUTLYING_TERRITORY_ZIP3.get(
                                    explicit_sf[i], frozenset()
                                ):
                                    return False
                            elif _territory_state_for_zip(p_int) != explicit_sf[i]:
                                return False
                        if (
                            eff_zip_chk
                            and eff_zip3_chk
                            and eff_zip_chk[:3] != eff_zip3_chk
                        ):
                            return False
                        return True
                    probe_loc: dict[str, Any] = dict(postal_pairs)
                    if explicit_sf[i] is not None and explicit_sf[i] > 0:
                        probe_loc["state_fips"] = explicit_sf[i]
                    if explicit_county_alias_name[i]:
                        probe_loc["county"] = explicit_county_alias_name[i]
                    if explicit_tract_raw[i]:
                        probe_loc["tract_geoid"] = explicit_tract_raw[i]
                    if explicit_place_raw[i]:
                        probe_loc["place_fips"] = explicit_place_raw[i]
                    if explicit_districts_raw[i]:
                        probe_loc.update(explicit_districts_raw[i])
                    if explicit_flags_raw[i]:
                        probe_loc.update(explicit_flags_raw[i])
                    # Include any non-stale explicit postal fields from this year so a
                    # repeated stale postal field that conflicts with a fresh postal field
                    # is also treated as incompatible.
                    if (
                        "zip_code" not in probe_loc
                        and explicit_zip_raw[i]
                        and explicit_zip_raw[i] != prev_stale_zip_by_hh[i]
                    ):
                        probe_loc["zip_code"] = explicit_zip_raw[i]
                    if (
                        "zcta" not in probe_loc
                        and explicit_zcta_raw[i]
                        and explicit_zcta_raw[i] != prev_stale_zcta_by_hh[i]
                    ):
                        probe_loc["zcta"] = explicit_zcta_raw[i]
                    if (
                        "three_digit_zip_code" not in probe_loc
                        and explicit_zip3_raw[i]
                        and explicit_zip3_raw[i] != prev_stale_zip3_by_hh[i]
                    ):
                        probe_loc["three_digit_zip_code"] = explicit_zip3_raw[i]
                    if (
                        len(_cf_probe_raw) == 5
                        and _cf_probe_raw.isascii()
                        and _cf_probe_raw.isdigit()
                    ):
                        probe_loc["county_fips"] = _cf_probe_raw
                    elif (
                        1 <= len(_cf_probe_raw) <= 3
                        and _cf_probe_raw.isascii()
                        and _cf_probe_raw.isdigit()
                        and int(_cf_probe_raw) > 0
                    ):
                        if explicit_sf[i] is not None and explicit_sf[i] > 0:
                            probe_loc["county_fips"] = (
                                f"{explicit_sf[i]:02d}{int(_cf_probe_raw):03d}"
                            )
                        else:
                            expanded_probe_cf = _expand_short_county_for_constraints(
                                _cf_probe_raw, probe_loc, fallback_sf=None
                            )
                            if expanded_probe_cf:
                                probe_loc["county_fips"] = expanded_probe_cf
                                probe_loc["state_fips"] = int(expanded_probe_cf[:2])
                    if len(probe_loc) <= len(postal_pairs):
                        return False
                    try:
                        _resolve_ds_cached(probe_loc)
                        return True
                    except GeographyConflictError:
                        return False

                compat_stale_postals: dict[str, str] = {}
                if (
                    explicit_zip_raw[i]
                    and explicit_zip_raw[i] == prev_stale_zip_by_hh[i]
                ):
                    if _stale_postal_compat_with_new_loc(
                        {"zip_code": explicit_zip_raw[i]}
                    ):
                        compat_stale_postals["zip_code"] = explicit_zip_raw[i]
                    else:
                        explicit_zip_raw[i] = ""
                        cleared_stale_zip_rows.add(i)
                if (
                    explicit_zcta_raw[i]
                    and explicit_zcta_raw[i] == prev_stale_zcta_by_hh[i]
                ):
                    if _stale_postal_compat_with_new_loc(
                        {"zcta": explicit_zcta_raw[i]}
                    ):
                        compat_stale_postals["zcta"] = explicit_zcta_raw[i]
                    else:
                        explicit_zcta_raw[i] = ""
                        cleared_stale_zcta_rows.add(i)
                if (
                    explicit_zip3_raw[i]
                    and explicit_zip3_raw[i] == prev_stale_zip3_by_hh[i]
                ):
                    if _stale_postal_compat_with_new_loc(
                        {"three_digit_zip_code": explicit_zip3_raw[i]}
                    ):
                        compat_stale_postals["three_digit_zip_code"] = (
                            explicit_zip3_raw[i]
                        )
                    else:
                        explicit_zip3_raw[i] = ""
                        cleared_stale_zip3_rows.add(i)
                if len(
                    compat_stale_postals
                ) > 1 and not _stale_postal_compat_with_new_loc(compat_stale_postals):
                    if "zip_code" in compat_stale_postals:
                        explicit_zip_raw[i] = ""
                        cleared_stale_zip_rows.add(i)
                    if "zcta" in compat_stale_postals:
                        explicit_zcta_raw[i] = ""
                        cleared_stale_zcta_rows.add(i)
                    if "three_digit_zip_code" in compat_stale_postals:
                        explicit_zip3_raw[i] = ""
                        cleared_stale_zip3_rows.add(i)
                else:
                    if "zip_code" in compat_stale_postals:
                        prev_stale_zip_by_hh[i] = ""
                    if "zcta" in compat_stale_postals:
                        prev_stale_zcta_by_hh[i] = ""
                    if "three_digit_zip_code" in compat_stale_postals:
                        prev_stale_zip3_by_hh[i] = ""
                zip_s = explicit_zip_raw[i]
                zcta_s = explicit_zcta_raw[i]
                zip3_s = explicit_zip3_raw[i]
                tract_s = explicit_tract_raw[i]
                place_s_un = explicit_place_raw[i]
                cf_s = explicit_cf_raw[i]
                dist_c = explicit_districts_raw[i]
                cf_sf = (
                    int(cf_s[:2])
                    if len(cf_s) == 5 and cf_s.isascii() and cf_s.isdigit()
                    else None
                )
                zip_terr_sf = (
                    _territory_state_for_zip(int(zip_s))
                    if zip_s and zip_s.isdigit()
                    else None
                )
                zip_mil_code = (
                    _military_state_for_zip(int(zip_s))
                    if zip_s and zip_s.isdigit()
                    else None
                )
                zcta_terr_sf = (
                    _territory_state_for_zip(int(zcta_s))
                    if zcta_s and zcta_s.isdigit()
                    else None
                )
                zcta_mil_code = (
                    _military_state_for_zip(int(zcta_s))
                    if zcta_s and zcta_s.isdigit()
                    else None
                )
                has_postal_continental = (
                    (bool(zip_s) and zip_terr_sf is None and zip_mil_code is None)
                    or (bool(zcta_s) and zcta_terr_sf is None and zcta_mil_code is None)
                    or (bool(zip3_s) and not zip_s and not zcta_s)
                )
                has_unanchored_place = bool(place_s_un)
                has_district = bool(dist_c)
                sf_for_ct_check = (
                    explicit_sf[i]
                    if (explicit_sf[i] is not None and explicit_sf[i] > 0)
                    else prev_sf_by_hh[i]
                )
                cand_cf_ct = (
                    cf_s
                    if (len(cf_s) == 5 and cf_s.isascii() and cf_s.isdigit())
                    else (
                        f"{sf_for_ct_check:02d}{int(cf_s):03d}"
                        if (
                            1 <= len(cf_s) <= 3
                            and cf_s.isascii()
                            and cf_s.isdigit()
                            and int(cf_s) > 0
                            and 1 <= sf_for_ct_check <= 99
                        )
                        else ""
                    )
                )
                is_ct_planning_region = (
                    cand_cf_ct in CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS
                )
                has_true_flags = bool(explicit_true_flags_raw[i]) and not (
                    explicit_sf[i] is None
                    and not cf_s
                    and (
                        bool(prev_mil_code_by_hh[i])
                        or prev_sf_by_hh[i] in OUTLYING_TERRITORY_STATE_FIPS
                    )
                )
                has_false_flag_ruling_out_default = False
                if (
                    explicit_flags_raw[i]
                    and any(not v for v in explicit_flags_raw[i].values())
                    and not cf_s
                ):
                    eff_sf_for_flag = (
                        explicit_sf[i]
                        if (explicit_sf[i] is not None and explicit_sf[i] > 0)
                        else prev_sf_by_hh[i]
                    )
                    if (
                        eff_sf_for_flag > 0
                        and eff_sf_for_flag not in OUTLYING_TERRITORY_STATE_FIPS
                        and not explicit_mil_code[i]
                        and not prev_mil_code_by_hh[i]
                    ):
                        def_cf_f = (
                            prev_cf_by_hh[i]
                            if (
                                prev_cf_by_hh[i]
                                and (
                                    explicit_sf[i] is None
                                    or explicit_sf[i] == prev_sf_by_hh[i]
                                )
                            )
                            else _us_resolver().first_county_fips_for_state(
                                eff_sf_for_flag
                            )
                        )
                        if def_cf_f:
                            try:
                                _resolve_ds_cached(
                                    {
                                        "state_fips": eff_sf_for_flag,
                                        "county_fips": def_cf_f,
                                        **explicit_flags_raw[i],
                                    }
                                )
                            except GeographyConflictError:
                                has_false_flag_ruling_out_default = True
                resolve_by_postal = (
                    (
                        has_postal_continental
                        or bool(tract_s)
                        or has_unanchored_place
                        or has_district
                        or has_true_flags
                        or has_false_flag_ruling_out_default
                        or is_ct_planning_region
                    )
                    and explicit_sf[i] not in OUTLYING_TERRITORY_STATE_FIPS
                    and cf_sf not in OUTLYING_TERRITORY_STATE_FIPS
                    and not explicit_mil_code[i]
                    and (
                        bool(tract_s)
                        or has_unanchored_place
                        or has_district
                        or has_true_flags
                        or has_false_flag_ruling_out_default
                        or is_ct_planning_region
                        or prev_sf_by_hh[i] == 0
                        or prev_sf_by_hh[i] in OUTLYING_TERRITORY_STATE_FIPS
                        or bool(prev_mil_code_by_hh[i])
                        or (bool(zip_s) and bool(zcta_s))
                        or (bool(zip_s) and zip_s != prev_zip_by_hh[i])
                        or (bool(zcta_s) and zcta_s != prev_zip_by_hh[i])
                        or (bool(zip_s) and bool(zip3_s) and zip_s[:3] != zip3_s)
                        or (bool(zcta_s) and bool(zip3_s) and zcta_s[:3] != zip3_s)
                        or (
                            bool(zip3_s)
                            and not zip_s
                            and not zcta_s
                            and zip3_s != prev_zip3_by_hh[i]
                        )
                    )
                )
                if resolve_by_postal:
                    move_constraints_z: dict[str, Any] = {}
                    if tract_s:
                        move_constraints_z["tract_geoid"] = tract_s
                    if zip_s:
                        move_constraints_z["zip_code"] = zip_s
                    if zcta_s:
                        move_constraints_z["zcta"] = zcta_s
                    if zip3_s:
                        move_constraints_z["three_digit_zip_code"] = zip3_s
                    if explicit_sf[i] is not None:
                        move_constraints_z["state_fips"] = explicit_sf[i]
                    if len(cf_s) == 5 and cf_s.isascii() and cf_s.isdigit():
                        move_constraints_z["county_fips"] = cf_s
                    if explicit_county_alias_name[i]:
                        move_constraints_z["county"] = explicit_county_alias_name[i]
                    if place_s_un:
                        move_constraints_z["place_fips"] = place_s_un
                    if dist_c:
                        move_constraints_z.update(dist_c)
                    if explicit_flags_raw[i]:
                        move_constraints_z.update(explicit_flags_raw[i])
                    if (
                        "county_fips" not in move_constraints_z
                        and 1 <= len(cf_s) <= 3
                        and cf_s.isascii()
                        and cf_s.isdigit()
                        and int(cf_s) > 0
                    ):
                        # Assemble current-period constraints first and pass any
                        # carried prior state only as a fallback when testing
                        # short county suffixes (e.g. TX 2025 -> 061 + in_nyc=True).
                        fallback_sf_un = (
                            prev_sf_by_hh[i]
                            if prev_sf_by_hh[i] > 0
                            and prev_sf_by_hh[i] not in OUTLYING_TERRITORY_STATE_FIPS
                            and not prev_mil_code_by_hh[i]
                            else None
                        )
                        expanded_cf_z = _expand_short_county_for_constraints(
                            cf_s,
                            move_constraints_z,
                            fallback_sf=fallback_sf_un,
                        )
                        if expanded_cf_z:
                            move_constraints_z["county_fips"] = expanded_cf_z
                            if "state_fips" not in move_constraints_z:
                                move_constraints_z["state_fips"] = int(
                                    expanded_cf_z[:2]
                                )
                    # When refining an unanchored prior state/county row with
                    # a sub-county input (e.g. 2026 Westchester -> 2027 place_fips="84000"),
                    # inherit the carried county/state first if compatible so
                    # ambiguous 5-digit place codes do not jump states.
                    cand_z_list: list[dict[str, Any]] = []
                    if (
                        explicit_sf[i] is None
                        and not cf_s
                        and prev_sf_by_hh[i] > 0
                        and prev_sf_by_hh[i] not in OUTLYING_TERRITORY_STATE_FIPS
                        and not prev_mil_code_by_hh[i]
                    ):
                        if (
                            prev_cf_by_hh[i]
                            and len(prev_cf_by_hh[i]) == 5
                            and prev_cf_by_hh[i].isdigit()
                        ):
                            cand_z_list.append(
                                {
                                    **move_constraints_z,
                                    "state_fips": prev_sf_by_hh[i],
                                    "county_fips": prev_cf_by_hh[i],
                                }
                            )
                        cand_z_list.append(
                            {**move_constraints_z, "state_fips": prev_sf_by_hh[i]}
                        )
                    cand_z_list.append(move_constraints_z)
                    moved_res_z = None
                    last_z_err: GeographyConflictError | None = None
                    for cand_z in cand_z_list:
                        try:
                            moved_res_z = _resolve_ds_cached(cand_z)
                            break
                        except GeographyConflictError as exc:
                            last_z_err = exc
                            continue
                    if moved_res_z is not None:
                        if moved_res_z.block_geoid:
                            effective_bg[i] = moved_res_z.block_geoid
                            carried_any = True
                            moved_resolved_any = True
                            explicit_move_slots.setdefault(y_str, set()).add(i)
                            if is_coarse_us_geo_constraints(move_constraints_z):
                                coarse_rows_y.add(i)
                                dataset_coarse_constraints.setdefault(y_str, {})[i] = (
                                    dict(move_constraints_z)
                                )
                            else:
                                fine_rows_y.add(i)
                    elif last_z_err is not None:
                        if (
                            zip_s
                            or zcta_s
                            or zip3_s
                            or tract_s
                            or dist_c
                            or place_s_un
                            or has_true_flags
                        ):
                            raise last_z_err

        attrs = lookup_blocks(np.array(effective_bg, dtype=str))
        matched = attrs.matched
        for i, raw_bg in enumerate(cur_bg_strs):
            if raw_bg and raw_bg.upper() != "UNKNOWN" and not matched[i]:
                raise GeographyConflictError(
                    f"Unknown or invalid block_geoid={raw_bg!r} in dataset."
                )

        # Track state_fips & carry forward legacy county_fips into blank slots of
        # a stored county_fips array when block_geoid is unanchored and state is unchanged.
        updated_cf_list: list[str] | None = None
        orig_cf_raw: list[Any] | None = None
        cf_had_non_text = False
        carried_cf_rows: set[int] = set()
        cf_carried_any = False
        if cf_arr is not None:
            orig_cf_raw = np.asarray(cf_arr).tolist()[:n_hh]
            cf_had_non_text = any(
                v is not None
                and not isinstance(v, (str, bytes))
                and not (isinstance(v, float) and v != v)
                for v in orig_cf_raw
            )
            updated_cf_list = [_clean_county_fips_cell(v) for v in orig_cf_raw]

        sf_raw_ints: list[int] | None = None
        if sf_arr is not None:
            sf_raw_ints = []
            for v in np.asarray(sf_arr).tolist()[:n_hh]:
                try:
                    sf_raw_ints.append(int(v))
                except (TypeError, ValueError):
                    sf_raw_ints.append(0)

        eff_sf_list: list[int] = [6] * n_hh
        eff_mil_list: list[str] = [""] * n_hh
        eff_cf_list: list[str] = [""] * n_hh
        eff_place_list: list[str] = [""] * n_hh
        need_sf_write = False
        need_scs_write = False
        need_cf_write = False
        need_place_write = False
        need_in_nyc_write = False
        need_in_yonkers_write = False
        unanchored_stale_reconcile_rows: set[int] = set()
        zip_arr_cur = zip_holder.get_array(p) if zip_holder is not None else None
        updated_zip_list: list[str] | None = (
            [_clean_geo_str(v) for v in np.asarray(zip_arr_cur).tolist()[:n_hh]]
            if zip_arr_cur is not None
            else None
        )
        zip_carried_any = False
        updated_zip3_list: list[str] | None = (
            [_clean_geo_str(v) for v in np.asarray(zip3_arr).tolist()[:n_hh]]
            if zip3_arr is not None
            else None
        )
        zip3_carried_any = False
        scs_arr_cur = scs_holder.get_array(p) if scs_holder is not None else None
        scs_raw_strs: list[str] | None = (
            [_clean_geo_str(v).upper() for v in np.asarray(scs_arr_cur).tolist()[:n_hh]]
            if scs_arr_cur is not None
            else None
        )
        prior_sf_stored = sf_holder is not None and any(
            kp.start < p.start for kp in sf_holder.get_known_periods()
        )
        prior_cf_stored = cf_holder is not None and any(
            kp.start < p.start for kp in cf_holder.get_known_periods()
        )
        prior_place_stored = place_holder is not None and any(
            kp.start < p.start for kp in place_holder.get_known_periods()
        )
        in_nyc_at_p = (
            in_nyc_holder is not None and in_nyc_holder.get_array(p) is not None
        )
        prior_in_nyc_stored = in_nyc_holder is not None and any(
            kp.start < p.start for kp in in_nyc_holder.get_known_periods()
        )
        in_yonkers_at_p = (
            in_yonkers_holder is not None and in_yonkers_holder.get_array(p) is not None
        )
        prior_in_yonkers_stored = in_yonkers_holder is not None and any(
            kp.start < p.start for kp in in_yonkers_holder.get_known_periods()
        )
        eff_in_nyc_list: list[bool] = [False] * n_hh
        eff_in_yonkers_list: list[bool] = [False] * n_hh

        for i in range(n_hh):
            if matched[i]:
                prev_bg_by_hh[i] = effective_bg[i]
                prev_sf_by_hh[i] = int(effective_bg[i][:2])
                prev_mil_code_by_hh[i] = ""
                prev_cf_by_hh[i] = effective_bg[i][:5]
                eff_sf_list[i] = prev_sf_by_hh[i]
                eff_mil_list[i] = STATE_FIPS_TO_CODE.get(prev_sf_by_hh[i], "")
                eff_cf_list[i] = prev_cf_by_hh[i]
                eff_place_list[i] = explicit_place_raw[i] or str(
                    attrs.place_fips[i] or ""
                )
                prev_place_by_hh[i] = eff_place_list[i]
                prev_zip_by_hh[i] = str(attrs.zcta[i] or "")
                prev_zip3_by_hh[i] = (
                    prev_zip_by_hh[i][:3] if len(prev_zip_by_hh[i]) >= 3 else ""
                )
                eff_in_nyc_list[i] = eff_cf_list[i] in _NYC_COUNTIES
                eff_in_yonkers_list[i] = eff_cf_list[i] == "36119" and eff_place_list[
                    i
                ].endswith("84000")
                if raw_explicit_sf_all[i]:
                    prev_explicit_sf_by_hh[i] = set(raw_explicit_sf_all[i])
                # Unified stale-marker maintenance for explicit blocks, moves, and
                # carried blocks: keep omitted or repeated stale markers that still
                # conflict with effective_bg[i], and retire any column explicitly
                # supplied on the current row (including when replaced by a new
                # stale value) or now compatible with effective_bg[i].
                updated_cols_sf = (
                    explicit_sf_cols[i]
                    | explicit_mil_cols[i]
                    | {sc for sc, _ in cur_stale_sf[i]}
                    | {sc for sc, _ in cur_stale_mil[i]}
                )
                cand_stale_sf = set(cur_stale_sf[i]) | {
                    (sc, sf_v)
                    for (sc, sf_v) in prev_stale_sf_by_hh[i]
                    if sc not in updated_cols_sf
                }
                prev_stale_sf_by_hh[i] = {
                    (sc, sf_v)
                    for (sc, sf_v) in cand_stale_sf
                    if sf_v != prev_sf_by_hh[i]
                }
                prev_stale_mil_by_hh[i] = set(cur_stale_mil[i]) | {
                    (sc, mil_v)
                    for (sc, mil_v) in prev_stale_mil_by_hh[i]
                    if sc not in updated_cols_sf
                }
                updated_flags = set(explicit_flags_raw[i]) | {
                    fk for fk, _ in cur_stale_flags[i]
                }
                cand_stale_flags = set(cur_stale_flags[i]) | {
                    (fk, fval)
                    for (fk, fval) in prev_stale_flags_by_hh[i]
                    if fk not in updated_flags
                }
                kept_stale_flags: set[tuple[str, bool]] = set()
                for fk, fval in cand_stale_flags:
                    try:
                        _resolve_ds_cached({"block_geoid": effective_bg[i], fk: fval})
                    except GeographyConflictError:
                        kept_stale_flags.add((fk, fval))
                prev_stale_flags_by_hh[i] = kept_stale_flags
                if explicit_cf_raw[i]:
                    cf_raw_i = explicit_cf_raw[i]
                    if len(cf_raw_i) == 5 and cf_raw_i.isascii() and cf_raw_i.isdigit():
                        prev_explicit_cf_by_hh[i] = cf_raw_i
                    elif (
                        1 <= len(cf_raw_i) <= 3
                        and cf_raw_i.isascii()
                        and cf_raw_i.isdigit()
                        and int(cf_raw_i) > 0
                    ):
                        prev_explicit_cf_by_hh[i] = (
                            f"{prev_sf_by_hh[i]:02d}{int(cf_raw_i):03d}"
                        )
                if explicit_county_alias_fips[i]:
                    prev_explicit_county_alias_by_hh[i] = explicit_county_alias_fips[i]
                if explicit_place_raw[i]:
                    prev_explicit_place_by_hh[i] = explicit_place_raw[i]
                if explicit_tract_raw[i]:
                    prev_explicit_tract_by_hh[i] = explicit_tract_raw[i]
                if explicit_zip_raw[i]:
                    prev_explicit_zip_by_hh[i] = explicit_zip_raw[i]
                    prev_stale_zip_by_hh[i] = (
                        explicit_zip_raw[i]
                        if explicit_zip_raw[i] != prev_zip_by_hh[i]
                        else ""
                    )
                if explicit_zcta_raw[i]:
                    prev_explicit_zcta_by_hh[i] = explicit_zcta_raw[i]
                    prev_stale_zcta_by_hh[i] = (
                        explicit_zcta_raw[i]
                        if explicit_zcta_raw[i] != prev_zip_by_hh[i]
                        else ""
                    )
                if explicit_zip3_raw[i]:
                    prev_explicit_zip3_by_hh[i] = explicit_zip3_raw[i]
                    prev_stale_zip3_by_hh[i] = (
                        explicit_zip3_raw[i]
                        if explicit_zip3_raw[i] != prev_zip3_by_hh[i]
                        else ""
                    )
                if explicit_districts_raw[i]:
                    prev_explicit_districts_by_hh[i] = dict(explicit_districts_raw[i])
                continue
            prev_sf_before = prev_sf_by_hh[i]
            prev_mil_before = prev_mil_code_by_hh[i]
            prev_cf_before = prev_cf_by_hh[i]
            prev_place_before = prev_place_by_hh[i]
            prev_zip_before = prev_zip_by_hh[i]
            raw_cf = explicit_cf_raw[i]
            raw_place = explicit_place_raw[i]
            raw_zip = explicit_zip_raw[i] or explicit_zcta_raw[i]
            raw_postals: list[tuple[str, str]] = [
                (p_lbl, p_val)
                for p_lbl, p_val in (
                    ("zip_code", explicit_zip_raw[i]),
                    ("zcta", explicit_zcta_raw[i]),
                )
                if p_val
            ]
            raw_zip3 = explicit_zip3_raw[i]
            cf_sf_inferred = (
                int(raw_cf[:2])
                if len(raw_cf) == 5 and raw_cf.isascii() and raw_cf.isdigit()
                else None
            )
            zip_terr_sf = None
            zip_terr_cfs: frozenset[str] | None = None
            zip_mil_code = None
            for _, p_val in raw_postals:
                if not p_val.isdigit():
                    continue
                p_int = int(p_val)
                p_tsf = _territory_state_for_zip(p_int)
                if p_tsf is not None and zip_terr_sf is None:
                    zip_terr_sf = p_tsf
                p_tcfs = _territory_counties_for_zip(p_int)
                if p_tcfs is not None:
                    zip_terr_cfs = (
                        p_tcfs if zip_terr_cfs is None else (zip_terr_cfs & p_tcfs)
                    )
                p_mil = _military_state_for_zip(p_int)
                if p_mil is not None and zip_mil_code is None:
                    zip_mil_code = p_mil
            zip3_terr_sf = (
                _exclusive_territory_state_for_zip3(int(raw_zip3))
                if raw_zip3 and raw_zip3.isdigit()
                else None
            )
            zip3_mil_code = (
                _military_state_for_zip3(int(raw_zip3))
                if raw_zip3 and raw_zip3.isdigit()
                else None
            )
            has_any_explicit_geo = (
                explicit_sf[i] is not None
                or bool(explicit_mil_code[i])
                or bool(raw_cf)
                or bool(raw_place)
                or bool(raw_zip)
                or bool(raw_zip3)
            )
            eff_mil_i = (
                explicit_mil_code[i]
                or zip_mil_code
                or zip3_mil_code
                or (
                    prev_mil_before
                    if explicit_sf[i] is None
                    and cf_sf_inferred is None
                    and zip_terr_sf is None
                    and zip3_terr_sf is None
                    else ""
                )
            )
            eff_sf_i = (
                0
                if eff_mil_i
                else (
                    explicit_sf[i]
                    if explicit_sf[i] is not None
                    else (
                        cf_sf_inferred
                        if cf_sf_inferred is not None
                        else (
                            zip_terr_sf
                            if zip_terr_sf is not None
                            else (
                                zip3_terr_sf
                                if zip3_terr_sf is not None
                                else prev_sf_before
                            )
                        )
                    )
                )
            )
            if eff_mil_i:
                if raw_cf:
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: county_fips={raw_cf!r} "
                        f"cannot be set for Armed Forces code {eff_mil_i!r}."
                    )
                if explicit_zcta_raw[i]:
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: zcta={explicit_zcta_raw[i]!r} "
                        f"is unsupported for Armed Forces code {eff_mil_i!r}."
                    )
                if explicit_true_flags_raw[i]:
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: {sorted(explicit_true_flags_raw[i])} "
                        f"cannot be True for Armed Forces code {eff_mil_i!r}."
                    )
                for p_lbl, p_val in raw_postals:
                    if (
                        not p_val.isdigit()
                        or _military_state_for_zip(int(p_val)) != eff_mil_i
                    ):
                        raise GeographyConflictError(
                            f"Conflicting dataset geography: {p_lbl}={p_val!r} does not "
                            f"belong to Armed Forces code {eff_mil_i!r}."
                        )
                    if raw_zip3 and p_val[:3] != raw_zip3:
                        raise GeographyConflictError(
                            f"Conflicting dataset geography: {p_lbl}={p_val!r} does not "
                            f"match three_digit_zip_code={raw_zip3!r}."
                        )
                if raw_zip3 and int(raw_zip3) not in MILITARY_POSTAL_ZIP3.get(
                    eff_mil_i, frozenset()
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: three_digit_zip_code={raw_zip3!r} "
                        f"does not belong to Armed Forces code {eff_mil_i!r}."
                    )
            elif eff_sf_i in OUTLYING_TERRITORY_STATE_FIPS:
                if explicit_zcta_raw[i]:
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: zcta={explicit_zcta_raw[i]!r} "
                        f"is unsupported for outlying territory {STATE_FIPS_TO_CODE.get(eff_sf_i)!r}."
                    )
                if explicit_true_flags_raw[i]:
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: {sorted(explicit_true_flags_raw[i])} "
                        f"cannot be True for territory {STATE_FIPS_TO_CODE.get(eff_sf_i)!r}."
                    )
                for p_lbl, p_val in raw_postals:
                    if (
                        not p_val.isdigit()
                        or _territory_state_for_zip(int(p_val)) != eff_sf_i
                    ):
                        raise GeographyConflictError(
                            f"Conflicting dataset geography: {p_lbl}={p_val!r} does not "
                            f"belong to territory {STATE_FIPS_TO_CODE.get(eff_sf_i)!r}."
                        )
                    if raw_zip3 and p_val[:3] != raw_zip3:
                        raise GeographyConflictError(
                            f"Conflicting dataset geography: {p_lbl}={p_val!r} does not "
                            f"match three_digit_zip_code={raw_zip3!r}."
                        )
                if raw_zip3 and int(raw_zip3) not in OUTLYING_TERRITORY_ZIP3.get(
                    eff_sf_i, frozenset()
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset geography: three_digit_zip_code={raw_zip3!r} "
                        f"does not belong to territory {STATE_FIPS_TO_CODE.get(eff_sf_i)!r}."
                    )
                if (
                    len(raw_postals) > 1
                    and zip_terr_cfs is not None
                    and not zip_terr_cfs
                ):
                    raise GeographyConflictError(
                        f"Conflicting dataset territory geography: {dict(raw_postals)} "
                        f"belong to different islands in {STATE_FIPS_TO_CODE.get(eff_sf_i)!r}."
                    )
            if eff_sf_i != prev_sf_before or eff_mil_i != prev_mil_before:
                prev_cf_by_hh[i] = ""
                prev_place_by_hh[i] = ""
                prev_zip_by_hh[i] = ""
                prev_zip3_by_hh[i] = ""
            norm_cf = ""
            if (
                len(raw_cf) == 5
                and raw_cf.isascii()
                and raw_cf.isdigit()
                and (eff_sf_i <= 0 or int(raw_cf[:2]) == eff_sf_i)
            ):
                norm_cf = raw_cf
            elif (
                1 <= len(raw_cf) <= 3
                and raw_cf.isascii()
                and raw_cf.isdigit()
                and int(raw_cf) > 0
                and 1 <= eff_sf_i <= 99
            ):
                norm_cf = f"{eff_sf_i:02d}{int(raw_cf):03d}"
            elif (
                zip_terr_sf is not None
                and zip_terr_sf == eff_sf_i
                and zip_terr_cfs
                and len(zip_terr_cfs) == 1
            ):
                norm_cf = next(iter(zip_terr_cfs))
            if norm_cf in CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS:
                norm_cf = CT_PLANNING_REGION_TO_LEGACY_COUNTY_FIPS[norm_cf]
            if eff_sf_i in OUTLYING_TERRITORY_STATE_FIPS and norm_cf:
                for p_lbl, p_val in raw_postals:
                    p_tcfs = (
                        _territory_counties_for_zip(int(p_val))
                        if p_val.isdigit()
                        else None
                    )
                    if p_tcfs is not None and norm_cf not in p_tcfs:
                        raise GeographyConflictError(
                            f"Conflicting dataset territory geography: {p_lbl}={p_val!r} "
                            f"does not belong to county_fips={norm_cf!r}."
                        )
            # If place_fips is explicitly supplied in period p without an explicit
            # county, check whether the prior county is compatible with that place;
            # if not (e.g. 2025 Manhattan 36061 -> 2026 Mount Vernon place 49121),
            # derive the county for the new place so stale 2025 county_fips does not
            # bleed into 2026 sales tax or county-level calculations.
            if not norm_cf and raw_place and eff_sf_i > 0:
                prior_cf_ok = False
                if prev_cf_by_hh[i] and int(prev_cf_by_hh[i][:2]) == eff_sf_i:
                    try:
                        resolve_block_geoid(
                            {
                                "state_fips": eff_sf_i,
                                "county_fips": prev_cf_by_hh[i],
                                "place_fips": raw_place,
                            }
                        )
                        prior_cf_ok = True
                    except GeographyConflictError:
                        prior_cf_ok = False
                if not prior_cf_ok:
                    try:
                        derived_cf = resolve_block_geoid(
                            {"state_fips": eff_sf_i, "place_fips": raw_place}
                        ).county_fips
                        if derived_cf:
                            norm_cf = derived_cf
                    except GeographyConflictError:
                        pass
            explicit_terr_blank_cf = (
                eff_sf_i in OUTLYING_TERRITORY_STATE_FIPS
                and not norm_cf
                and not raw_cf
                and bool(raw_zip3)
                and not raw_zip
            )
            if norm_cf:
                prev_cf_by_hh[i] = norm_cf
                if updated_cf_list is not None and (
                    not updated_cf_list[i]
                    or (len(updated_cf_list[i]) < 5 and len(norm_cf) == 5)
                    or (i in unanchored_moved_rows and updated_cf_list[i] != norm_cf)
                ):
                    updated_cf_list[i] = norm_cf
                    carried_cf_rows.add(i)
                    cf_carried_any = True
            elif explicit_terr_blank_cf:
                prev_cf_by_hh[i] = ""
            elif (
                updated_cf_list is not None
                and not raw_cf
                and prev_cf_by_hh[i]
                and (eff_sf_i <= 0 or int(prev_cf_by_hh[i][:2]) == eff_sf_i)
            ):
                updated_cf_list[i] = prev_cf_by_hh[i]
                carried_cf_rows.add(i)
                cf_carried_any = True
            prev_sf_by_hh[i] = eff_sf_i
            prev_mil_code_by_hh[i] = eff_mil_i
            eff_sf_list[i] = 0 if eff_mil_i else (eff_sf_i if eff_sf_i > 0 else 6)
            eff_mil_list[i] = eff_mil_i or STATE_FIPS_TO_CODE.get(eff_sf_list[i], "")
            eff_cf_list[i] = norm_cf or (
                ""
                if explicit_terr_blank_cf
                else (
                    prev_cf_by_hh[i]
                    if (
                        not raw_cf
                        and prev_cf_by_hh[i]
                        and (eff_sf_i <= 0 or int(prev_cf_by_hh[i][:2]) == eff_sf_i)
                    )
                    else ""
                )
            )
            zip_moved_reset = (
                (prev_sf_before > 0 and eff_sf_i > 0 and eff_sf_i != prev_sf_before)
                or (
                    eff_mil_i != prev_mil_before
                    and (bool(eff_mil_i) or bool(prev_mil_before))
                )
                or i in unanchored_moved_rows
                or (
                    bool(prev_cf_before)
                    and bool(eff_cf_list[i])
                    and eff_cf_list[i] != prev_cf_before
                )
            )
            eff_zip_i = (
                raw_zip
                if (
                    raw_zip
                    or zip_moved_reset
                    or i in cleared_stale_zip_rows
                    or i in cleared_stale_zcta_rows
                )
                else prev_zip_by_hh[i]
            )
            eff_zip3_i = (
                raw_zip3
                or (eff_zip_i[:3] if len(eff_zip_i) >= 3 else "")
                or (
                    ""
                    if (
                        zip_moved_reset
                        or i in cleared_stale_zip3_rows
                        or i in cleared_stale_zip_rows
                        or i in cleared_stale_zcta_rows
                    )
                    else prev_zip3_by_hh[i]
                )
            )
            prev_zip_by_hh[i] = eff_zip_i
            prev_zip3_by_hh[i] = eff_zip3_i
            if updated_zip_list is not None and (
                (i in cleared_stale_zip_rows and updated_zip_list[i] != eff_zip_i)
                or (not updated_zip_list[i] and eff_zip_i)
            ):
                updated_zip_list[i] = eff_zip_i
                zip_carried_any = True
            if updated_zip3_list is not None and (
                (
                    (i in cleared_stale_zip3_rows or i in cleared_stale_zip_rows)
                    and updated_zip3_list[i] != eff_zip3_i
                )
                or (not updated_zip3_list[i] and eff_zip3_i)
            ):
                updated_zip3_list[i] = eff_zip3_i
                zip3_carried_any = True
            if (
                not has_any_explicit_geo
                and not effective_bg[i]
                and (
                    prev_sf_before in OUTLYING_TERRITORY_STATE_FIPS
                    or bool(prev_mil_before)
                )
            ):
                inferred_slots.setdefault(y_str, set()).add(i)
            state_changed = (
                prev_sf_before > 0 and eff_sf_i > 0 and eff_sf_i != prev_sf_before
            ) or (
                eff_mil_i != prev_mil_before
                and (bool(eff_mil_i) or bool(prev_mil_before))
            )
            first_known_legacy_at_p = (
                prev_sf_before == 0
                and not prev_mil_before
                and not prev_cf_before
                and not prev_place_before
                and not prev_zip_before
                and has_any_explicit_geo
            )
            legacy_moved_at_p = (
                state_changed
                or first_known_legacy_at_p
                or (
                    bool(prev_cf_before) and bool(norm_cf) and norm_cf != prev_cf_before
                )
                or (
                    bool(prev_place_before)
                    and bool(raw_place)
                    and raw_place != prev_place_before
                )
            )
            if legacy_moved_at_p:
                explicit_move_slots.setdefault(y_str, set()).add(i)
            is_state_only_outlying_row = (
                (eff_sf_i in OUTLYING_TERRITORY_STATE_FIPS or bool(eff_mil_i))
                and not effective_bg[i]
                and has_any_explicit_geo
                and not raw_cf
                and not norm_cf
                and not explicit_county_alias_fips[i]
                and not raw_place
                and not raw_zip
                and not raw_zip3
                and not explicit_zcta_raw[i]
                and not explicit_terr_blank_cf
            )
            if is_state_only_outlying_row:
                ds_inherited_outlying_slots.setdefault(y_str, set()).add(i)
                if state_changed:
                    explicit_move_slots.get(y_str, set()).discard(i)
            if eff_mil_i:
                if sf_raw_ints is None or sf_raw_ints[i] != 0:
                    need_sf_write = True
                if scs_raw_strs is None or scs_raw_strs[i] != eff_mil_i:
                    need_scs_write = True
            elif eff_sf_i in OUTLYING_TERRITORY_STATE_FIPS:
                if sf_raw_ints is None or sf_raw_ints[i] != eff_sf_i:
                    need_sf_write = True
                if (
                    prev_mil_before
                    and (scs_raw_strs is None or scs_raw_strs[i] != eff_mil_list[i])
                ) or (
                    scs_raw_strs is not None
                    and eff_mil_list[i]
                    and scs_raw_strs[i] != eff_mil_list[i]
                ):
                    need_scs_write = True
                if eff_cf_list[i]:
                    if updated_cf_list is not None:
                        if updated_cf_list[i] != eff_cf_list[i]:
                            updated_cf_list[i] = eff_cf_list[i]
                            carried_cf_rows.add(i)
                            cf_carried_any = True
                    else:
                        need_cf_write = True
                elif (
                    explicit_terr_blank_cf
                    and prev_cf_before
                    and updated_cf_list is None
                ):
                    need_cf_write = True
            else:
                if (
                    (
                        state_changed
                        or i in unanchored_moved_rows
                        or explicit_sf[i] is not None
                    )
                    and sf_arr is None
                ) or (
                    sf_raw_ints is not None
                    and eff_sf_i > 0
                    and sf_raw_ints[i] != eff_sf_i
                ):
                    need_sf_write = True
                if (
                    prev_mil_before
                    and (scs_raw_strs is None or scs_raw_strs[i] != eff_mil_list[i])
                ) or (
                    scs_raw_strs is not None
                    and eff_mil_list[i]
                    and scs_raw_strs[i] != eff_mil_list[i]
                ):
                    need_scs_write = True
                if state_changed and not eff_cf_list[i] and eff_sf_i > 0:
                    # Both when county_fips column is absent in period p and when it
                    # has a blank/None cell after a state move (e.g. GU -> TX),
                    # populate the destination state's canonical county_fips.
                    canon_cf = resolve_block_geoid({"state_fips": eff_sf_i}).county_fips
                    eff_cf_list[i] = canon_cf
                    prev_cf_by_hh[i] = canon_cf
                    if updated_cf_list is not None:
                        updated_cf_list[i] = canon_cf
                        carried_cf_rows.add(i)
                        cf_carried_any = True
                    elif prior_cf_stored:
                        need_cf_write = True
                elif (
                    cf_arr is None
                    and prior_cf_stored
                    and (bool(norm_cf) or state_changed)
                ):
                    need_cf_write = True

            county_changed = bool(eff_cf_list[i]) and eff_cf_list[i] != prev_cf_before
            if raw_place:
                eff_place_list[i] = raw_place
            elif state_changed or county_changed:
                eff_place_list[i] = ""
                if place_arr is None and prior_place_stored:
                    need_place_write = True
            else:
                eff_place_list[i] = prev_place_by_hh[i]
            prev_place_by_hh[i] = eff_place_list[i]
            place_changed = eff_place_list[i] != prev_place_before

            eff_in_nyc_list[i] = eff_cf_list[i] in _NYC_COUNTIES
            eff_in_yonkers_list[i] = eff_cf_list[i] == "36119" and (
                eff_place_list[i] in ("84000", "3684000")
            )
            if (
                explicit_flags_raw[i]
                and not eff_mil_i
                and eff_sf_i > 0
                and eff_sf_i not in OUTLYING_TERRITORY_STATE_FIPS
                and eff_cf_list[i]
            ):
                _resolve_ds_cached(
                    {
                        "state_fips": eff_sf_i,
                        "county_fips": eff_cf_list[i],
                        **explicit_flags_raw[i],
                    }
                )
            if raw_explicit_sf_all[i]:
                prev_explicit_sf_by_hh[i] = set(raw_explicit_sf_all[i])
            updated_cols_sf_u = (
                explicit_sf_cols[i]
                | explicit_mil_cols[i]
                | {sc for sc, _ in cur_stale_sf[i]}
                | {sc for sc, _ in cur_stale_mil[i]}
            )
            cand_stale_sf_u = set(cur_stale_sf[i]) | {
                (sc, sf_v)
                for (sc, sf_v) in prev_stale_sf_by_hh[i]
                if sc not in updated_cols_sf_u
            }
            prev_stale_sf_by_hh[i] = {
                (sc, sf_v)
                for (sc, sf_v) in cand_stale_sf_u
                if bool(eff_mil_i) or (eff_sf_i > 0 and sf_v != eff_sf_i)
            }
            cand_stale_mil_u = set(cur_stale_mil[i]) | {
                (sc, mil_v)
                for (sc, mil_v) in prev_stale_mil_by_hh[i]
                if sc not in updated_cols_sf_u
            }
            prev_stale_mil_by_hh[i] = {
                (sc, mil_v) for (sc, mil_v) in cand_stale_mil_u if mil_v != eff_mil_i
            }
            updated_flags_u = set(explicit_flags_raw[i]) | {
                fk for fk, _ in cur_stale_flags[i]
            }
            cand_stale_flags_u = set(cur_stale_flags[i]) | {
                (fk, fval)
                for (fk, fval) in prev_stale_flags_by_hh[i]
                if fk not in updated_flags_u
            }
            kept_stale_flags_u: set[tuple[str, bool]] = set()
            for fk, fval in cand_stale_flags_u:
                if fval and (eff_mil_i or eff_sf_i in OUTLYING_TERRITORY_STATE_FIPS):
                    kept_stale_flags_u.add((fk, fval))
                elif (
                    eff_sf_i > 0
                    and eff_sf_i not in OUTLYING_TERRITORY_STATE_FIPS
                    and not eff_mil_i
                ):
                    probe_u: dict[str, Any] = {"state_fips": eff_sf_i, fk: fval}
                    if eff_cf_list[i]:
                        probe_u["county_fips"] = eff_cf_list[i]
                    try:
                        _resolve_ds_cached(probe_u)
                    except GeographyConflictError:
                        kept_stale_flags_u.add((fk, fval))
            prev_stale_flags_by_hh[i] = kept_stale_flags_u
            if (
                cur_stale_sf[i]
                or cur_stale_mil[i]
                or cur_stale_flags[i]
                or state_changed
                or i in unanchored_moved_rows
            ):
                unanchored_stale_reconcile_rows.add(i)
                if any(sc == "state_fips" for sc, _ in cur_stale_sf[i]):
                    need_sf_write = True
            if norm_cf:
                prev_explicit_cf_by_hh[i] = norm_cf
            if explicit_county_alias_fips[i]:
                prev_explicit_county_alias_by_hh[i] = explicit_county_alias_fips[i]
            if raw_place:
                prev_explicit_place_by_hh[i] = raw_place
            if raw_zip:
                prev_explicit_zip_by_hh[i] = raw_zip
                prev_stale_zip_by_hh[i] = ""
                if explicit_zcta_raw[i]:
                    prev_stale_zcta_by_hh[i] = ""
            if raw_zip3:
                prev_explicit_zip3_by_hh[i] = raw_zip3
                prev_stale_zip3_by_hh[i] = ""
            if state_changed or county_changed or place_changed:
                if not in_nyc_at_p and prior_in_nyc_stored:
                    need_in_nyc_write = True
                if not in_yonkers_at_p and prior_in_yonkers_stored:
                    need_in_yonkers_write = True

        if cf_carried_any and updated_cf_list is not None:
            if cf_had_non_text and orig_cf_raw is not None:
                mixed_cf = np.empty(n_hh, dtype=object)
                for i in range(n_hh):
                    mixed_cf[i] = (
                        updated_cf_list[i] if i in carried_cf_rows else orig_cf_raw[i]
                    )
                simulation.set_input("county_fips", p, mixed_cf)
            else:
                simulation.set_input(
                    "county_fips", p, np.array(updated_cf_list, dtype=str)
                )
        elif need_cf_write and cf_holder is not None:
            simulation.set_input("county_fips", p, np.array(eff_cf_list, dtype=str))

        if need_sf_write and sf_holder is not None:
            simulation.set_input("state_fips", p, np.array(eff_sf_list, dtype=np.int32))

        if need_scs_write and scs_holder is not None:
            simulation.set_input("state_code_str", p, np.array(eff_mil_list, dtype=str))

        if zip_carried_any and updated_zip_list is not None and zip_holder is not None:
            simulation.set_input("zip_code", p, np.array(updated_zip_list, dtype=str))

        if (
            zip3_carried_any
            and updated_zip3_list is not None
            and zip3_holder is not None
        ):
            simulation.set_input(
                "three_digit_zip_code", p, np.array(updated_zip3_list, dtype=str)
            )

        if cleared_stale_zcta_rows and zcta_holder is not None:
            zcta_cur = zcta_holder.get_array(p)
            if zcta_cur is not None:
                zcta_vals = [
                    _clean_geo_str(v) for v in np.asarray(zcta_cur).tolist()[:n_hh]
                ]
                for idx_z in cleared_stale_zcta_rows:
                    if idx_z < len(zcta_vals):
                        zcta_vals[idx_z] = ""
                simulation.set_input("zcta", p, np.array(zcta_vals, dtype=str))

        if need_place_write and place_holder is not None:
            simulation.set_input("place_fips", p, np.array(eff_place_list, dtype=str))

        if need_in_nyc_write and in_nyc_holder is not None:
            simulation.set_input("in_nyc", p, np.array(eff_in_nyc_list, dtype=bool))

        if need_in_yonkers_write and in_yonkers_holder is not None:
            simulation.set_input(
                "in_yonkers", p, np.array(eff_in_yonkers_list, dtype=bool)
            )

        if cleared_territory_bg and bg_arr is None:
            simulation.set_input("block_geoid", p, np.array(effective_bg, dtype=str))

        if unanchored_stale_reconcile_rows:
            for st_var in ("state_code", "state_name", "state_code_str"):
                if st_var not in simulation.tax_benefit_system.variables:
                    continue
                st_h = simulation.get_holder(st_var)
                st_existing = st_h.get_array(p)
                if st_existing is None:
                    continue
                st_vals = (
                    st_existing.decode_to_str().tolist()
                    if hasattr(st_existing, "decode_to_str")
                    else [
                        v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        for v in np.asarray(st_existing).tolist()
                    ]
                )
                changed_st = False
                for i in unanchored_stale_reconcile_rows:
                    if matched[i] or i >= len(st_vals):
                        continue
                    eff_code_i = eff_mil_list[i] or STATE_FIPS_TO_CODE.get(
                        eff_sf_list[i], ""
                    )
                    if eff_code_i and st_vals[i] != eff_code_i:
                        st_vals[i] = eff_code_i
                        changed_st = True
                if changed_st:
                    if st_var in ("state_code", "state_name"):
                        simulation.set_input(
                            st_var,
                            p,
                            st_h.variable.possible_values.encode(
                                np.array(st_vals, dtype=str)
                            ),
                        )
                    else:
                        simulation.set_input(st_var, p, np.array(st_vals, dtype=str))
            for fv_name, fv_holder in flag_holders.items():
                fv_existing = fv_holder.get_array(p)
                if fv_existing is None:
                    continue
                fv_vals = [bool(x) for x in np.asarray(fv_existing).tolist()]
                changed_fv = False
                for i in unanchored_stale_reconcile_rows:
                    if matched[i] or i >= len(fv_vals):
                        continue
                    for fk_s, fval_s in cur_stale_flags[i]:
                        if fk_s == fv_name and fv_vals[i] == fval_s:
                            fv_vals[i] = not fval_s
                            changed_fv = True
                if changed_fv:
                    simulation.set_input(fv_name, p, np.array(fv_vals, dtype=bool))

        if null_flag_rows_map:
            from microcosm.geo.countries.us import (
                COUNTY_FLAG_CONDITIONS,
                PLACE_FLAG_CONDITIONS,
                STATE_FLAG_CONDITIONS,
            )

            def _derive_us_flag_for_row(fv_n: str, row_idx: int) -> bool:
                sf_r = eff_sf_list[row_idx]
                cf_r = eff_cf_list[row_idx]
                pl_r = eff_place_list[row_idx]
                if (
                    not cf_r
                    and sf_r > 0
                    and sf_r not in OUTLYING_TERRITORY_STATE_FIPS
                    and eff_mil_list[row_idx] not in ("AA", "AE", "AP")
                ):
                    try:
                        cf_r = _resolve_ds_cached({"state_fips": sf_r}).county_fips
                    except GeographyConflictError:
                        cf_r = ""
                if fv_n == "in_nyc":
                    if cf_r in _NYC_COUNTIES:
                        return True
                if fv_n in PLACE_FLAG_CONDITIONS:
                    req_sf, req_pl = PLACE_FLAG_CONDITIONS[fv_n]
                    if sf_r != int(req_sf) or not pl_r:
                        return False
                    pl_s = str(pl_r).strip()
                    if len(pl_s) == 7 and pl_s.isascii() and pl_s.isdigit():
                        return int(pl_s[:2]) == int(req_sf) and int(pl_s[2:]) == int(
                            req_pl
                        )
                    return (
                        pl_s.isascii() and pl_s.isdigit() and int(pl_s) == int(req_pl)
                    )
                if fv_n in COUNTY_FLAG_CONDITIONS:
                    return (
                        bool(cf_r)
                        and cf_r.isascii()
                        and cf_r.isdigit()
                        and int(cf_r) == int(COUNTY_FLAG_CONDITIONS[fv_n])
                    )
                if fv_n in STATE_FLAG_CONDITIONS:
                    return sf_r == int(STATE_FLAG_CONDITIONS[fv_n])
                return False

            for fv_name, fv_holder in flag_holders.items():
                null_rows_f = null_flag_rows_map.get((y_str_early, fv_name), ())
                if not null_rows_f:
                    continue
                fv_existing = fv_holder.get_array(p)
                if fv_existing is None:
                    continue
                has_prior_fv = any(
                    kp.start < p.start for kp in fv_holder.get_known_periods()
                )
                if (
                    not has_prior_fv
                    and len(null_rows_f) >= n_hh
                    and all(idx in null_rows_f for idx in range(n_hh))
                ):
                    fv_holder.delete_arrays(p)
                    continue
                fv_vals = [bool(x) for x in np.asarray(fv_existing).tolist()]
                changed_fv = False
                for idx in null_rows_f:
                    if idx >= len(fv_vals):
                        continue
                    derived_fv = _derive_us_flag_for_row(fv_name, idx)
                    if fv_vals[idx] != derived_fv:
                        fv_vals[idx] = derived_fv
                        changed_fv = True
                if changed_fv:
                    simulation.set_input(fv_name, p, np.array(fv_vals, dtype=bool))

        null_enum_rows_map = getattr(simulation, "_dataset_null_enum_rows", None)
        if null_enum_rows_map:
            y_str_null = str(p.start.year)
            for st_var in ("state_code", "state_name", "state_code_str"):
                null_rows_s = null_enum_rows_map.get((st_var, y_str_null))
                if (
                    not null_rows_s
                    or st_var not in simulation.tax_benefit_system.variables
                ):
                    continue
                st_h = simulation.get_holder(st_var)
                st_existing = st_h.get_array(p)
                if st_existing is None:
                    null_enum_rows_map.pop((st_var, y_str_null), None)
                    continue
                has_prior_st = any(
                    kp.start < p.start for kp in st_h.get_known_periods()
                )
                if (
                    not has_prior_st
                    and len(null_rows_s) >= n_hh
                    and all(idx in null_rows_s for idx in range(n_hh))
                ):
                    st_h.delete_arrays(p)
                    null_enum_rows_map.pop((st_var, y_str_null), None)
                    continue
                st_vals = (
                    st_existing.decode_to_str().tolist()
                    if hasattr(st_existing, "decode_to_str")
                    else [
                        v.decode("utf-8") if isinstance(v, bytes) else str(v)
                        for v in np.asarray(st_existing).tolist()
                    ]
                )
                changed_st_n = False
                for idx in null_rows_s:
                    if idx >= len(st_vals):
                        continue
                    eff_code_i = eff_mil_list[idx] or STATE_FIPS_TO_CODE.get(
                        eff_sf_list[idx], ""
                    )
                    if (
                        not eff_code_i
                        and matched[idx]
                        and len(effective_bg[idx]) >= 2
                        and effective_bg[idx][:2].isdigit()
                    ):
                        eff_code_i = STATE_FIPS_TO_CODE.get(
                            int(effective_bg[idx][:2]), ""
                        )
                    if (
                        not eff_code_i
                        and eff_cf_list[idx]
                        and len(eff_cf_list[idx]) == 5
                        and eff_cf_list[idx].isdigit()
                    ):
                        eff_code_i = STATE_FIPS_TO_CODE.get(
                            int(eff_cf_list[idx][:2]), ""
                        )
                    if eff_code_i and st_vals[idx] != eff_code_i:
                        st_vals[idx] = eff_code_i
                        changed_st_n = True
                if changed_st_n:
                    if st_var in ("state_code", "state_name"):
                        simulation.set_input(
                            st_var,
                            p,
                            st_h.variable.possible_values.encode(
                                np.array(st_vals, dtype=str)
                            ),
                        )
                    else:
                        simulation.set_input(st_var, p, np.array(st_vals, dtype=str))
                null_enum_rows_map.pop((st_var, y_str_null), None)

        for i_c in range(n_hh):
            if cur_bg_strs[i_c] or i_c in fine_rows_y:
                prev_coarse_by_hh[i_c] = False
            elif i_c in coarse_rows_y:
                prev_coarse_by_hh[i_c] = True
        dataset_coarse_slots[str(p.start.year)] = {
            i_c for i_c, is_c in enumerate(prev_coarse_by_hh) if is_c
        }

        if not matched.any():
            if bg_had_non_canonical:
                simulation.set_input(
                    "block_geoid", p, np.array(effective_bg, dtype=str)
                )
            continue

        # If this period had an explicit blank/partial block_geoid array and
        # carried valid blocks from an earlier year — or resolved a new block
        # after an explicit move away from the prior year's block — populate
        # block_geoid so Core never reads blank "" or a stale prior block.
        if (
            (bg_arr is not None and carried_any)
            or bg_had_non_canonical
            or moved_resolved_any
            or bool(dataset_year_geo_constraints.get(y_str))
        ):
            simulation.set_input("block_geoid", p, np.array(effective_bg, dtype=str))

        # Detect compatible non-ZCTA postal ZIP codes (e.g. HUD SAFMR 66036)
        # stored alongside matched blocks so dataset loading preserves them.
        dataset_preserved_zips: list[str] = [""] * n_hh
        if "zip_code" in simulation.tax_benefit_system.variables:
            zc_h_ds = simulation.get_holder("zip_code")
            zc_arr_ds = zc_h_ds.get_array(p)
            if zc_arr_ds is not None:
                from microcosm.geo.countries.us import (
                    _known_zcta_set,
                    _unpopulated_zcta_jurisdictions,
                )

                known_zctas_ds = _known_zcta_set(_us_resolver()._spine_path)
                unpop_ds = _unpopulated_zcta_jurisdictions(_us_resolver()._spine_path)
                zcta_ds_list = attrs.zcta.tolist()
                for i, raw_z in enumerate(np.asarray(zc_arr_ds).tolist()[:n_hh]):
                    if not matched[i]:
                        continue
                    z_s = _normalize_zip5_cell(raw_z)
                    if z_s and z_s.isascii() and z_s.isdigit():
                        z_int = int(z_s)
                        if 1 <= z_int <= 99950 and z_int not in known_zctas_ds:
                            z_pad = f"{z_int:05d}"
                            bg_zcta = str(zcta_ds_list[i] or "")
                            bg_cf_i = (
                                int(effective_bg[i][:5])
                                if len(effective_bg[i]) >= 5
                                and effective_bg[i][:5].isdigit()
                                else 0
                            )
                            unpop_cfs = unpop_ds.get(z_int, ((), ()))[0]
                            if z_pad != bg_zcta and (
                                not bg_zcta
                                or z_pad[:3] == bg_zcta[:3]
                                or (bg_cf_i > 0 and bg_cf_i in unpop_cfs)
                            ):
                                dataset_preserved_zips[i] = z_pad
        any_ds_preserved_zip = any(dataset_preserved_zips)

        if matched.all():
            for var_name in derived_vars:
                if var_name == "zip_code" and any_ds_preserved_zip:
                    continue
                holder = simulation.get_holder(var_name)
                if holder.get_array(p) is not None:
                    delete_input_values(holder, p)
            if any_ds_preserved_zip:
                simulation.set_input(
                    "zip_code",
                    p,
                    np.array(
                        [
                            dataset_preserved_zips[i] or str(attrs.zcta[i] or "")
                            for i in range(n_hh)
                        ],
                        dtype=str,
                    ),
                )
            continue

        _patch_us_derived_columns_for_rows(
            simulation,
            p,
            effective_bg,
            matched,
            derived_vars=derived_vars,
            fips_to_county_idx=fips_to_county_idx,
            attrs=attrs,
            preserved_zips=dataset_preserved_zips if any_ds_preserved_zip else None,
        )

    simulation._inferred_geo_slots = inferred_slots
    simulation._geo_barrier_slots = (
        {k: set(v) for k, v in preserve_barriers.items() if v}
        if preserve_barriers
        else {}
    )
    simulation._explicit_move_slots = {
        k: set(v) for k, v in explicit_move_slots.items() if v
    }
    simulation._inherited_outlying_substate_slots = {
        k: set(v) for k, v in ds_inherited_outlying_slots.items() if v
    }
    simulation._dataset_year_geo_constraints = {
        k: {rk: dict(rv) for rk, rv in v.items() if rv}
        for k, v in dataset_year_geo_constraints.items()
        if v
    }
    simulation._inferred_cf_slots = {}
    if any(dataset_coarse_slots.values()):
        simulation._coarse_geo_slots = dataset_coarse_slots
    if any(dataset_coarse_constraints.values()):
        simulation._coarse_geo_constraints = {
            k: {rk: dict(rv) for rk, rv in v.items() if rv}
            for k, v in dataset_coarse_constraints.items()
            if v
        }
    if hasattr(simulation, "_record_county_input_types"):
        simulation._record_county_input_types()


def resolve_simulation_geography(
    simulation,
    *,
    axis_targets_by_var_year: Mapping[tuple[str, str], set[int]] | None = None,
    axis_targets_any_year: Mapping[str, set[int]] | None = None,
    proto_hh_count: int | None = None,
    proto_supplied_var_years: Mapping[int, set[tuple[str, str]]] | None = None,
    default_period: Any = None,
    blank_flat_slots: set[tuple[str, str, int]] | None = None,
) -> None:
    """Resolve flat (build_from_variables) or axis-expanded US geography inputs."""
    if getattr(simulation, "is_over_dataset", False):
        reconcile_dataset_geography(simulation)
        return
    prev_syncing = getattr(simulation, "_syncing_geo_input", False)
    simulation._syncing_geo_input = True
    try:
        _resolve_simulation_geography_impl(
            simulation,
            axis_targets_by_var_year=axis_targets_by_var_year,
            axis_targets_any_year=axis_targets_any_year,
            proto_hh_count=proto_hh_count,
            proto_supplied_var_years=proto_supplied_var_years,
            default_period=default_period,
            blank_flat_slots=blank_flat_slots,
        )
    finally:
        simulation._syncing_geo_input = prev_syncing


def _resolve_simulation_geography_impl(
    simulation,
    *,
    axis_targets_by_var_year: Mapping[tuple[str, str], set[int]] | None = None,
    axis_targets_any_year: Mapping[str, set[int]] | None = None,
    proto_hh_count: int | None = None,
    proto_supplied_var_years: Mapping[int, set[tuple[str, str]]] | None = None,
    default_period: Any = None,
    blank_flat_slots: set[tuple[str, str, int]] | None = None,
) -> None:
    from policyengine_us.tools.period_branch import delete_input_values

    known_by_var: dict[str, list] = {}
    for var_name in GEOGRAPHY_CONSTRAINT_VARIABLES:
        if var_name not in simulation.tax_benefit_system.variables:
            continue
        holder = simulation.get_holder(var_name)
        periods = list(holder.get_known_periods())
        if periods:
            known_by_var[var_name] = periods

    def _earliest_sim_year() -> str | None:
        years: list[str] = []
        for pop in simulation.populations.values():
            for h in pop._holders.values():
                for kp in h.get_known_periods():
                    cand = _period_to_year_str(kp)
                    if cand is not None:
                        years.append(cand)
        if years:
            return min(years)
        dp = (
            default_period
            if default_period is not None
            else getattr(simulation, "default_input_period", None)
        )
        return _period_to_year_str(dp) if dp is not None else None

    if not known_by_var:
        # Unconstrained flat US household: anchor at earliest simulation year
        # to the default CA block and mark it inferred so later edits carry.
        y_str = _earliest_sim_year()
        if (
            y_str is not None
            and simulation.household.count > 0
            and "block_geoid" in simulation.tax_benefit_system.variables
        ):
            simulation.set_input(
                "block_geoid",
                y_str,
                np.array(
                    [default_ca_block_geoid()] * simulation.household.count,
                    dtype=str,
                ),
            )
            slots = dict(getattr(simulation, "_inferred_geo_slots", None) or {})
            slots.setdefault(y_str, set()).update(range(simulation.household.count))
            simulation._inferred_geo_slots = slots
        return

    if set(known_by_var) == {"block_geoid"}:
        # Validate explicit block_geoid inputs and carry prior-year blocks into
        # blank "" cells on later periods (recording them as inferred).
        holder = simulation.get_holder("block_geoid")
        n_hh = simulation.household.count
        sorted_bg_periods = sorted(
            known_by_var["block_geoid"], key=lambda kp: (kp.start, str(kp))
        )
        slots = dict(getattr(simulation, "_inferred_geo_slots", None) or {})
        prev_bg_by_row: list[str] = [""] * n_hh
        for p in sorted_bg_periods:
            y_p = _period_to_year_str(p)
            arr = holder.get_array(p)
            if arr is None:
                continue
            raw_list = np.asarray(arr).tolist()
            normalized: list[str] = []
            changed = False
            for idx, raw in enumerate(raw_list):
                text = raw.decode("utf-8") if isinstance(raw, bytes) else str(raw)
                stripped = text.strip()
                if stripped:
                    canonical = resolve_block_geoid(
                        {"block_geoid": stripped}
                    ).block_geoid
                    normalized.append(canonical)
                    if idx < n_hh:
                        prev_bg_by_row[idx] = canonical
                    if canonical != text:
                        changed = True
                elif idx < n_hh and prev_bg_by_row[idx]:
                    normalized.append(prev_bg_by_row[idx])
                    if y_p is not None:
                        slots.setdefault(y_p, set()).add(idx)
                    changed = True
                else:
                    default_bg = default_ca_block_geoid()
                    normalized.append(default_bg)
                    if idx < n_hh:
                        prev_bg_by_row[idx] = default_bg
                    if y_p is not None:
                        slots.setdefault(y_p, set()).add(idx)
                    changed = True
            if changed:
                simulation.set_input("block_geoid", p, np.array(normalized, dtype=str))
        simulation._inferred_geo_slots = slots
        return

    row_constraints_by_year: dict[str, list[dict[str, Any]]] = {}
    n_households = simulation.household.count
    non_text_county_fips_years: set[str] = set()
    has_axis_context = bool(axis_targets_by_var_year or axis_targets_any_year)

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
                if hasattr(arr, "possible_values"):
                    valid_enum_indices = {item.index for item in arr.possible_values}
                    for raw_idx in np.asarray(arr).tolist()[:n_households]:
                        if raw_idx not in valid_enum_indices:
                            raise GeographyConflictError(
                                f"Unknown {var_name} enum ordinal {raw_idx!r}."
                            )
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
                if blank_flat_slots and (var_name, y_str, idx) in blank_flat_slots:
                    continue
                if isinstance(vals[idx], str) and not vals[idx].strip():
                    continue
                if has_axis_context and proto_hh_count:
                    proto_idx = idx % proto_hh_count
                    targeted = (
                        proto_idx
                        in (axis_targets_by_var_year or {}).get((var_name, y_str), ())
                    ) or (proto_idx in (axis_targets_any_year or {}).get(var_name, ()))
                    explicitly_supplied = proto_supplied_var_years is not None and (
                        var_name,
                        y_str,
                    ) in proto_supplied_var_years.get(proto_idx, ())
                    if not targeted and not explicitly_supplied:
                        # Skip Core-filled defaults on rows whose prototype
                        # household neither targets an axis nor holds this var
                        # after preprocess_situation.
                        if (
                            var_name in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS
                            or not _clean_geo_str(vals[idx])
                        ):
                            continue
                if var_name in rows[idx] and _canonical_single_us_constraint(
                    var_name, rows[idx][var_name]
                ) != _canonical_single_us_constraint(var_name, vals[idx]):
                    raise GeographyConflictError(
                        f"Conflicting {var_name} values within year {y_str}: "
                        f"{rows[idx][var_name]!r} vs {vals[idx]!r}."
                    )
                rows[idx][var_name] = vals[idx]

    prev_resolved_by_row: list[ResolvedGeography | None] = [None] * n_households
    inferred_slots: dict[str, set[int]] = dict(
        getattr(simulation, "_inferred_geo_slots", None) or {}
    )
    coarse_slots: dict[str, set[int]] = {
        k: set(v)
        for k, v in (getattr(simulation, "_coarse_geo_slots", None) or {}).items()
    }
    pre_axis_coarse: dict[str, set[int]] = {k: set(v) for k, v in coarse_slots.items()}
    prev_coarse_by_row: list[bool] = [True] * n_households
    any_prior_territory_county = False

    for y_str in sorted(row_constraints_by_year):
        rows = row_constraints_by_year[y_str]
        resolved_results: list[ResolvedGeography] = []
        any_non_territory = False
        any_territory = False
        any_territory_county = False
        any_military = False
        for idx, row_dict in enumerate(rows):
            if row_dict.get("state_fips") == 0 and any(
                k in row_dict
                and str(row_dict[k]).strip().upper() in MILITARY_POSTAL_STATE_NAMES
                for k in ("state_code_str", "state_code", "state_name")
            ):
                row_dict = {k: v for k, v in row_dict.items() if k != "state_fips"}
            if not row_dict:
                res = (
                    prev_resolved_by_row[idx]
                    if prev_resolved_by_row[idx] is not None
                    else resolve_block_geoid({})
                )
                prev_resolved_by_row[idx] = res
                inferred_slots.setdefault(y_str, set()).add(idx)
                if prev_coarse_by_row[idx]:
                    coarse_slots.setdefault(y_str, set()).add(idx)
            else:
                res = resolve_block_geoid(row_dict)
                prev_resolved_by_row[idx] = res
                is_coarse_row = is_coarse_us_geo_constraints(row_dict)
                if not is_coarse_row and has_axis_context and proto_hh_count:
                    proto_idx = idx % proto_hh_count
                    was_pre_coarse = (
                        idx in pre_axis_coarse[y_str]
                        if y_str in pre_axis_coarse
                        else idx in pre_axis_coarse.get("__scalar__", ())
                    )
                    targeted_non_coarse = any(
                        (
                            not is_coarse_us_geo_constraints({k: row_dict[k]})
                            and (
                                proto_idx
                                in (axis_targets_by_var_year or {}).get((k, y_str), ())
                                or proto_idx in (axis_targets_any_year or {}).get(k, ())
                            )
                        )
                        for k in row_dict
                    )
                    non_bg_row = {
                        k: v for k, v in row_dict.items() if k != "block_geoid"
                    }
                    if (
                        was_pre_coarse
                        and not targeted_non_coarse
                        and is_coarse_us_geo_constraints(non_bg_row)
                    ):
                        is_coarse_row = True
                prev_coarse_by_row[idx] = is_coarse_row
                coarse_slots.setdefault(y_str, set())
                if is_coarse_row:
                    coarse_slots[y_str].add(idx)
                else:
                    coarse_slots[y_str].discard(idx)
            if res.is_outlying_territory:
                any_territory = True
                if res.state_code in SUPPORTED_PASSTHROUGH_STATE_CODES:
                    any_military = True
                if res.county_fips:
                    any_territory_county = True
            else:
                any_non_territory = True
            resolved_results.append(res)
        if any_territory_county:
            any_prior_territory_county = True
        keep_territory_county_col = any_territory_county or any_prior_territory_county
        if not any_non_territory:
            simulation.set_input(
                "block_geoid",
                y_str,
                np.array([""] * len(resolved_results), dtype=str),
            )
            if any_territory:
                sf_vals = [
                    r.state_fips if r.state_fips is not None else 6
                    for r in resolved_results
                ]
                simulation.set_input(
                    "state_fips", y_str, np.array(sf_vals, dtype=np.int32)
                )
                if any_military:
                    simulation.set_input(
                        "state_code_str",
                        y_str,
                        np.array(
                            [
                                r.state_code
                                or (
                                    STATE_FIPS_TO_CODE.get(int(r.state_fips), "")
                                    if r.state_fips is not None
                                    else ""
                                )
                                for r in resolved_results
                            ],
                            dtype=str,
                        ),
                    )
                if (
                    keep_territory_county_col
                    and y_str not in non_text_county_fips_years
                ):
                    simulation.set_input(
                        "county_fips",
                        y_str,
                        np.array([r.county_fips for r in resolved_results], dtype=str),
                    )
                elif any_territory_county and y_str in non_text_county_fips_years:
                    cf_holder_terr = simulation.get_holder("county_fips")
                    for p_cf in known_by_var.get("county_fips", ()):
                        if _period_to_year_str(p_cf) != y_str:
                            continue
                        cur_cf_arr = cf_holder_terr.get_array(p_cf)
                        if cur_cf_arr is None:
                            continue
                        raw_cf_list = np.asarray(cur_cf_arr, dtype=object).tolist()
                        repaired_cf: list[Any] = []
                        cf_changed = False
                        for raw_cell, res_i in zip(raw_cf_list, resolved_results):
                            cleaned_cell = _clean_county_fips_cell(raw_cell)
                            if (
                                not cleaned_cell or len(cleaned_cell) < 4
                            ) and res_i.county_fips:
                                repaired_cf.append(res_i.county_fips)
                                cf_changed = True
                            else:
                                repaired_cf.append(raw_cell)
                        if cf_changed:
                            simulation.set_input(
                                "county_fips",
                                p_cf,
                                np.array(repaired_cf, dtype=object),
                            )
                if any(bool(r.preserved_zip_code) for r in resolved_results):
                    simulation.set_input(
                        "zip_code",
                        y_str,
                        np.array(
                            [r.preserved_zip_code for r in resolved_results], dtype=str
                        ),
                    )
                if any(
                    bool(r.preserved_zip3_code) and not r.preserved_zip_code
                    for r in resolved_results
                ):
                    simulation.set_input(
                        "three_digit_zip_code",
                        y_str,
                        np.array(
                            [
                                r.preserved_zip3_code
                                or (
                                    r.preserved_zip_code[:3]
                                    if len(r.preserved_zip_code) >= 3
                                    else ""
                                )
                                for r in resolved_results
                            ],
                            dtype=str,
                        ),
                    )
            for alias_var in ("state_code", "state_name", "state_code_str"):
                if alias_var == "state_code_str" and any_military:
                    continue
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
            if any_military:
                simulation.set_input(
                    "state_code_str",
                    y_str,
                    np.array(
                        [
                            r.state_code
                            or (
                                STATE_FIPS_TO_CODE.get(int(r.state_fips), "")
                                if r.state_fips is not None
                                else ""
                            )
                            for r in resolved_results
                        ],
                        dtype=str,
                    ),
                )
        if keep_territory_county_col and y_str not in non_text_county_fips_years:
            simulation.set_input(
                "county_fips",
                y_str,
                np.array([r.county_fips for r in resolved_results], dtype=str),
            )
        any_preserved_zip = any(bool(r.preserved_zip_code) for r in resolved_results)
        if any_preserved_zip:
            zctas_res = lookup_blocks(
                np.array([r.block_geoid for r in resolved_results], dtype=str)
            ).zcta.tolist()
            simulation.set_input(
                "zip_code",
                y_str,
                np.array(
                    [
                        r.preserved_zip_code or str(z or "")
                        for r, z in zip(resolved_results, zctas_res)
                    ],
                    dtype=str,
                ),
            )
        any_preserved_zip3 = any(
            bool(r.preserved_zip3_code) and not r.preserved_zip_code
            for r in resolved_results
        )
        if any_preserved_zip3:
            zctas_res3 = lookup_blocks(
                np.array([r.block_geoid for r in resolved_results], dtype=str)
            ).zcta.tolist()
            simulation.set_input(
                "three_digit_zip_code",
                y_str,
                np.array(
                    [
                        r.preserved_zip3_code
                        or (
                            (r.preserved_zip_code or str(z or ""))[:3]
                            if len(r.preserved_zip_code or str(z or "")) >= 3
                            else ""
                        )
                        for r, z in zip(resolved_results, zctas_res3)
                    ],
                    dtype=str,
                ),
            )
        for var_name, periods in known_by_var.items():
            if var_name == "block_geoid":
                continue
            if var_name == "state_fips" and any_territory:
                continue
            if var_name == "state_code_str" and any_military:
                continue
            if var_name == "county_fips" and (
                y_str in non_text_county_fips_years or keep_territory_county_col
            ):
                if y_str in non_text_county_fips_years:
                    cf_holder_rec = simulation.get_holder("county_fips")
                    for p_cf in periods:
                        if _period_to_year_str(p_cf) != y_str:
                            continue
                        cur_cf_arr = cf_holder_rec.get_array(p_cf)
                        if cur_cf_arr is None:
                            continue
                        raw_cf_list = np.asarray(cur_cf_arr, dtype=object).tolist()
                        repaired_cf: list[Any] = []
                        cf_changed = False
                        for raw_cell, res_i in zip(raw_cf_list, resolved_results):
                            cleaned_cell = _clean_county_fips_cell(raw_cell)
                            if (
                                not cleaned_cell or len(cleaned_cell) < 4
                            ) and res_i.county_fips:
                                repaired_cf.append(res_i.county_fips)
                                cf_changed = True
                            else:
                                repaired_cf.append(raw_cell)
                        if cf_changed:
                            simulation.set_input(
                                "county_fips",
                                p_cf,
                                np.array(repaired_cf, dtype=object),
                            )
                continue
            if var_name == "zip_code" and any_preserved_zip:
                continue
            if var_name == "three_digit_zip_code" and any_preserved_zip3:
                continue
            if (
                var_name in REDUNDANT_DERIVED_GEOGRAPHY_INPUTS
                or var_name == "county_fips"
            ):
                holder = simulation.get_holder(var_name)
                for p in periods:
                    if _period_to_year_str(p) == y_str:
                        delete_input_values(holder, p)

    simulation._inferred_geo_slots = inferred_slots
    simulation._coarse_geo_slots = coarse_slots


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
    if getattr(simulation, "_loading_dataset", False):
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
    if isinstance(value, (list, tuple)):
        vals = list(value)
        if len(vals) != n_hh:
            raise ValueError(
                f"Expected {n_hh} value(s) for {variable_name}, got {len(vals)}."
            )
    else:
        arr = np.asarray(value)
        if arr.ndim == 0:
            vals = [arr.item()] * n_hh
        else:
            vals = arr.tolist()
            if len(vals) != n_hh:
                raise ValueError(
                    f"Expected {n_hh} value(s) for {variable_name}, got {len(vals)}."
                )

    preserve_county_fips = variable_name == "county_fips" and any(
        v is not None and not isinstance(v, (str, bytes)) for v in vals
    )

    from policyengine_us.tools.period_branch import _input_keys

    prev_inferred_y = set(
        (getattr(simulation, "_inferred_geo_slots", None) or {}).get(y_str, set())
    )
    visible_branches_now = set(simulation._get_visible_branch_names())
    visible_branch_order_pre = list(simulation._get_visible_branch_names())
    input_keys_pre = _input_keys(simulation)

    def _explicit_pre_array(var_name: str, holder, kp):
        if holder is None:
            return None
        h_is_inp = getattr(holder, "_is_input", None)
        for vb in visible_branch_order_pre:
            cand = holder._get_array_from_storage(kp, vb)
            if cand is None:
                continue
            if (var_name, vb, kp) in input_keys_pre and (
                h_is_inp is None or h_is_inp(kp, vb)
            ):
                return cand
            break
        return None

    # Check existing block_geoid (and territory county_fips) per row across
    # periods <= p_obj (skipping blank "" entries so carried anchors survive,
    # while stopping if an intervening period moved to an unanchored outlying
    # territory GU/MP/VI or wrote a move barrier so a prior block is never
    # resurrected). Also record the latest non-inferred source period per block
    # so older postal ZIPs cannot be resurrected across a newer explicit anchor.
    existing_blocks: list[str] = [""] * n_hh
    existing_block_source_periods: list[Any] = [None] * n_hh
    blocked_bg_rows: set[int] = set()
    all_inferred_slots = getattr(simulation, "_inferred_geo_slots", None) or {}
    all_barrier_slots = getattr(simulation, "_geo_barrier_slots", None) or {}
    bg_holder = simulation.get_holder("block_geoid")
    sf_holder = (
        simulation.get_holder("state_fips")
        if "state_fips" in simulation.tax_benefit_system.variables
        else None
    )
    bg_candidates = sorted(
        {
            kp
            for kp in (
                set(bg_holder.get_known_periods())
                | (
                    set(sf_holder.get_known_periods())
                    if sf_holder is not None
                    else set()
                )
            )
            if kp.start <= p_obj.start
        },
        key=lambda kp: kp.start,
        reverse=True,
    )
    all_explicit_moves = getattr(simulation, "_explicit_move_slots", None) or {}
    existing_territory_sf: list[int] = [0] * n_hh
    for kp in bg_candidates:
        kp_y = _period_to_year_str(kp)
        kp_barriers = all_barrier_slots.get(kp_y, set()) if kp_y else set()
        kp_inferred = all_inferred_slots.get(kp_y, set()) if kp_y else set()
        kp_explicit_moves = all_explicit_moves.get(kp_y, set()) if kp_y else set()
        bg_arr = _explicit_pre_array("block_geoid", bg_holder, kp)
        sf_arr = _explicit_pre_array("state_fips", sf_holder, kp)
        row_strs = (
            [
                (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                for v in np.asarray(bg_arr).tolist()[:n_hh]
            ]
            if bg_arr is not None
            else [""] * n_hh
        )
        row_sfs = np.asarray(sf_arr).tolist()[:n_hh] if sf_arr is not None else []
        for idx in range(n_hh):
            if idx in blocked_bg_rows:
                continue
            if idx in kp_barriers and not existing_blocks[idx]:
                blocked_bg_rows.add(idx)
                continue
            s = row_strs[idx] if idx < len(row_strs) else ""
            if existing_blocks[idx]:
                # Keep scanning back while the found block was inferred so we
                # record the true explicit source period for ZIP recency checks.
                if (
                    existing_block_source_periods[idx] is None
                    and s == existing_blocks[idx]
                    and idx not in kp_inferred
                ):
                    existing_block_source_periods[idx] = kp
                continue
            if s:
                existing_blocks[idx] = s
                if idx not in kp_inferred:
                    existing_block_source_periods[idx] = kp
            elif idx in kp_explicit_moves:
                blocked_bg_rows.add(idx)
                if idx < len(row_sfs):
                    try:
                        sf_i = int(row_sfs[idx])
                        if sf_i in OUTLYING_TERRITORY_STATE_FIPS:
                            existing_territory_sf[idx] = sf_i
                    except (TypeError, ValueError):
                        pass
            elif idx < len(row_sfs):
                try:
                    sf_i = int(row_sfs[idx])
                    if sf_i in OUTLYING_TERRITORY_STATE_FIPS:
                        blocked_bg_rows.add(idx)
                        existing_territory_sf[idx] = sf_i
                    elif sf_i == 0:
                        blocked_bg_rows.add(idx)
                except (TypeError, ValueError):
                    pass
        if all(
            (existing_blocks[i] and existing_block_source_periods[i] is not None)
            or i in blocked_bg_rows
            for i in range(n_hh)
        ):
            break

    # Determine each row's current state_fips FIRST (from explicit inputs ONLY,
    # never cached formula outputs!) so prior-year county fallbacks never cross
    # state boundaries and calculating state_fips never changes edit behavior.
    existing_state_fips: list[int] = [0] * n_hh
    existing_military_code: list[str] = [""] * n_hh
    state_at_period_by_kp: dict[Any, list[int]] = {}
    military_at_period_by_kp: dict[Any, list[str]] = {}
    alias_holders_pre = [
        (alias, simulation.get_holder(alias))
        for alias in ("state_code", "state_name", "state_code_str")
        if alias in simulation.tax_benefit_system.variables
    ]
    sf_kp_sources = list(sf_holder.get_known_periods()) if sf_holder is not None else []
    for _, ah in alias_holders_pre:
        sf_kp_sources.extend(ah.get_known_periods())
    sf_cands = sorted(
        {kp for kp in sf_kp_sources if kp.start <= p_obj.start},
        key=lambda kp: kp.start,
        reverse=True,
    )
    for kp in sf_cands:
        kp_sfs = [0] * n_hh
        kp_mils = [""] * n_hh
        sf_arr = _explicit_pre_array("state_fips", sf_holder, kp)
        if sf_arr is not None:
            for idx, v_sf in enumerate(np.asarray(sf_arr).tolist()[:n_hh]):
                try:
                    iv = int(v_sf)
                    if iv in STATE_FIPS_TO_CODE:
                        kp_sfs[idx] = iv
                except (TypeError, ValueError):
                    pass
        for state_alias, sa_h in alias_holders_pre:
            sa_is_input = getattr(sa_h, "_is_input", None)
            sa_arr = None
            for vb in simulation._get_visible_branch_names():
                cand = sa_h._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if (state_alias, vb, kp) in input_keys_pre and (
                    sa_is_input is None or sa_is_input(kp, vb)
                ):
                    sa_arr = cand
                break
            if sa_arr is None:
                continue
            sa_vals = (
                sa_arr.decode_to_str().tolist()
                if hasattr(sa_arr, "decode_to_str")
                else np.asarray(sa_arr).tolist()
            )
            for idx, v_sa in enumerate(sa_vals[:n_hh]):
                if kp_sfs[idx] or v_sa is None:
                    continue
                code_s = (
                    (v_sa.decode("utf-8") if isinstance(v_sa, bytes) else str(v_sa))
                    .strip()
                    .upper()
                )
                mil_m = MILITARY_POSTAL_STATE_NAMES.get(code_s)
                if mil_m is not None:
                    if not kp_mils[idx]:
                        kp_mils[idx] = mil_m
                    if (
                        not existing_military_code[idx]
                        and not existing_state_fips[idx]
                        and not (
                            existing_blocks[idx]
                            and existing_block_source_periods[idx] is not None
                            and kp.start <= existing_block_source_periods[idx].start
                        )
                    ):
                        existing_military_code[idx] = mil_m
                    continue
                sf_m = STATE_CODE_TO_FIPS.get(code_s) or STATE_FULL_NAME_TO_FIPS.get(
                    code_s
                )
                if sf_m is not None:
                    kp_sfs[idx] = sf_m
        state_at_period_by_kp[kp] = kp_sfs
        military_at_period_by_kp[kp] = kp_mils
        for idx in range(n_hh):
            if (
                not existing_state_fips[idx]
                and not existing_military_code[idx]
                and kp_sfs[idx]
            ):
                existing_state_fips[idx] = kp_sfs[idx]

    existing_county_fips: list[str] = [""] * n_hh
    cf_holder = simulation.get_holder("county_fips")
    c_holder = (
        simulation.get_holder("county")
        if "county" in simulation.tax_benefit_system.variables
        else None
    )
    cs_holder = (
        simulation.get_holder("county_str")
        if "county_str" in simulation.tax_benefit_system.variables
        else None
    )
    county_kp_union = set(cf_holder.get_known_periods()) | set(sf_cands)
    if c_holder is not None:
        county_kp_union |= set(c_holder.get_known_periods())
    if cs_holder is not None:
        county_kp_union |= set(cs_holder.get_known_periods())
    county_cands = sorted(
        (kp for kp in county_kp_union if kp.start <= p_obj.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    c_is_input = getattr(c_holder, "_is_input", None) if c_holder is not None else None
    cs_is_input = (
        getattr(cs_holder, "_is_input", None) if cs_holder is not None else None
    )
    name_to_fips_pre, value_to_fips_pre, _ = _county_lookup_tables()
    blocked_county_rows: set[int] = set()
    blank_terr_cf_period_by_row: list[Any] = [None] * n_hh
    inferred_slots_pre = getattr(simulation, "_inferred_geo_slots", None) or {}
    for kp in county_cands:
        kp_sfs = state_at_period_by_kp.get(kp)
        kp_mils = military_at_period_by_kp.get(kp)
        if kp.start < p_obj.start:
            if kp_sfs is not None:
                for idx in range(n_hh):
                    if (
                        existing_state_fips[idx]
                        and kp_sfs[idx]
                        and kp_sfs[idx] != existing_state_fips[idx]
                    ):
                        blocked_county_rows.add(idx)
            if kp_mils is not None:
                for idx in range(n_hh):
                    if kp_mils[idx] and not existing_military_code[idx]:
                        blocked_county_rows.add(idx)

        def _cf_state_ok(row_i: int, cf_val: str) -> bool:
            if row_i in blocked_county_rows or not cf_val:
                return False
            if existing_military_code[row_i]:
                return False
            if len(cf_val) == 5 and cf_val.isascii() and cf_val.isdigit():
                return (
                    existing_state_fips[row_i] == 0
                    or int(cf_val[:2]) == existing_state_fips[row_i]
                )
            return True

        cf_arr = _explicit_pre_array("county_fips", cf_holder, kp)
        if cf_arr is not None:
            kp_y_cf = _period_to_year_str(kp)
            kp_inf_cf = inferred_slots_pre.get(kp_y_cf, set()) if kp_y_cf else set()
            row_cfs = [
                _clean_county_fips_cell(v) for v in np.asarray(cf_arr).tolist()[:n_hh]
            ]
            for idx, cf in enumerate(row_cfs):
                if not existing_county_fips[idx]:
                    if not cf:
                        if (
                            idx not in kp_inf_cf
                            and existing_state_fips[idx]
                            in OUTLYING_TERRITORY_STATE_FIPS
                        ):
                            blocked_county_rows.add(idx)
                            if (
                                blank_terr_cf_period_by_row[idx] is None
                                or kp.start > blank_terr_cf_period_by_row[idx]
                            ):
                                blank_terr_cf_period_by_row[idx] = kp.start
                    elif _cf_state_ok(idx, cf):
                        existing_county_fips[idx] = cf

        if c_holder is not None and not all(
            existing_blocks[i] or existing_county_fips[i] or i in blocked_county_rows
            for i in range(n_hh)
        ):
            c_arr = None
            for vb in simulation._get_visible_branch_names():
                cand = c_holder._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("county", vb, kp) in input_keys_pre and (
                    c_is_input is None or c_is_input(kp, vb)
                ):
                    c_arr = cand
                break
            if c_arr is not None:
                c_fips = county_enum_to_fips(np.asarray(c_arr)).tolist()[:n_hh]
                for idx, cf in enumerate(c_fips):
                    if not existing_county_fips[idx] and _cf_state_ok(idx, str(cf)):
                        existing_county_fips[idx] = str(cf)

        if cs_holder is not None and not all(
            existing_blocks[i] or existing_county_fips[i] or i in blocked_county_rows
            for i in range(n_hh)
        ):
            cs_arr = None
            for vb in simulation._get_visible_branch_names():
                cand = cs_holder._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("county_str", vb, kp) in input_keys_pre and (
                    cs_is_input is None or cs_is_input(kp, vb)
                ):
                    cs_arr = cand
                break
            if cs_arr is not None:
                for idx, raw_cs in enumerate(np.asarray(cs_arr).tolist()[:n_hh]):
                    if existing_county_fips[idx] or raw_cs is None:
                        continue
                    cs_s = (
                        (
                            raw_cs.decode("utf-8")
                            if isinstance(raw_cs, bytes)
                            else str(raw_cs)
                        )
                        .strip()
                        .upper()
                    )
                    cf_mapped = name_to_fips_pre.get(cs_s) or value_to_fips_pre.get(
                        cs_s
                    )
                    if cf_mapped and _cf_state_ok(idx, str(cf_mapped)):
                        existing_county_fips[idx] = str(cf_mapped)

        if all(
            existing_blocks[i] or existing_county_fips[i] or i in blocked_county_rows
            for i in range(n_hh)
        ):
            break

    existing_place_fips: list[str] = [""] * n_hh
    if "place_fips" in simulation.tax_benefit_system.variables and any(
        not b for b in existing_blocks
    ):
        pl_holder = simulation.get_holder("place_fips")
        pl_is_input = getattr(pl_holder, "_is_input", None)
        pl_cands = sorted(
            (kp for kp in pl_holder.get_known_periods() if kp.start <= p_obj.start),
            key=lambda kp: kp.start,
            reverse=True,
        )
        pl_blocked_rows: set[int] = set()
        for kp in pl_cands:
            kp_sfs = state_at_period_by_kp.get(kp)
            if kp_sfs is not None and kp.start < p_obj.start:
                for idx in range(n_hh):
                    if (
                        existing_state_fips[idx]
                        and kp_sfs[idx]
                        and kp_sfs[idx] != existing_state_fips[idx]
                    ):
                        pl_blocked_rows.add(idx)
            pl_arr = None
            for vb in simulation._get_visible_branch_names():
                cand = pl_holder._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("place_fips", vb, kp) in input_keys_pre and (
                    pl_is_input is None or pl_is_input(kp, vb)
                ):
                    pl_arr = cand
                break
            if pl_arr is None:
                continue
            for idx, raw_pl in enumerate(np.asarray(pl_arr).tolist()[:n_hh]):
                if (
                    existing_blocks[idx]
                    or existing_place_fips[idx]
                    or idx in pl_blocked_rows
                ):
                    continue
                pl_s = _clean_geo_str(raw_pl)
                if pl_s and pl_s.lower() not in ("0", "00000", "nan", "none", "<na>"):
                    existing_place_fips[idx] = pl_s
            if all(
                existing_blocks[i] or existing_place_fips[i] or i in pl_blocked_rows
                for i in range(n_hh)
            ):
                break

    existing_preserved_zips: list[str] = [""] * n_hh
    existing_preserved_zip3s: list[str] = [""] * n_hh
    postal_blocked_at_or_before: list[Any] = [None] * n_hh
    for kp in sf_cands:
        if kp.start >= p_obj.start:
            continue
        kp_sfs = state_at_period_by_kp.get(kp)
        kp_mils = military_at_period_by_kp.get(kp)
        for idx in range(n_hh):
            if postal_blocked_at_or_before[idx] is not None:
                continue
            if existing_state_fips[idx]:
                if (
                    kp_sfs and kp_sfs[idx] and kp_sfs[idx] != existing_state_fips[idx]
                ) or (kp_mils and kp_mils[idx]):
                    postal_blocked_at_or_before[idx] = kp.start
            elif existing_military_code[idx]:
                if (kp_sfs and kp_sfs[idx]) or (
                    kp_mils
                    and kp_mils[idx]
                    and kp_mils[idx] != existing_military_code[idx]
                ):
                    postal_blocked_at_or_before[idx] = kp.start
    has_bg_or_terr = (
        any(existing_blocks)
        or any(existing_territory_sf)
        or any(existing_military_code)
    )
    if "zip_code" in simulation.tax_benefit_system.variables and has_bg_or_terr:
        zc_holder = simulation.get_holder("zip_code")
        zc_is_input = getattr(zc_holder, "_is_input", None)
        cur_bg_zctas = lookup_blocks(np.array(existing_blocks, dtype=str)).zcta.tolist()
        zip_search_done: list[bool] = [
            not (
                bool(existing_blocks[i])
                or bool(existing_territory_sf[i])
                or bool(existing_military_code[i])
            )
            for i in range(n_hh)
        ]
        for kp in sorted(
            (kp for kp in zc_holder.get_known_periods() if kp.start <= p_obj.start),
            key=lambda kp: kp.start,
            reverse=True,
        ):
            for idx in range(n_hh):
                if not zip_search_done[idx] and (
                    (
                        existing_block_source_periods[idx] is not None
                        and kp.start < existing_block_source_periods[idx].start
                    )
                    or (
                        postal_blocked_at_or_before[idx] is not None
                        and kp.start <= postal_blocked_at_or_before[idx]
                    )
                    or (
                        blank_terr_cf_period_by_row[idx] is not None
                        and kp.start < blank_terr_cf_period_by_row[idx]
                    )
                ):
                    zip_search_done[idx] = True
            if all(zip_search_done):
                break
            zc_arr = None
            for vb in simulation._get_visible_branch_names():
                cand = zc_holder._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("zip_code", vb, kp) in input_keys_pre and (
                    zc_is_input is None or zc_is_input(kp, vb)
                ):
                    zc_arr = cand
                break
            if zc_arr is None:
                continue
            for idx, raw_z in enumerate(np.asarray(zc_arr).tolist()[:n_hh]):
                if zip_search_done[idx]:
                    continue
                if (
                    isinstance(raw_z, (float, np.floating))
                    and np.isfinite(raw_z)
                    and float(raw_z).is_integer()
                ):
                    z_s = str(int(raw_z))
                else:
                    z_s = _clean_geo_str(raw_z)
                    if (
                        len(z_s) == 10
                        and z_s[5] == "-"
                        and z_s[:5].isascii()
                        and z_s[:5].isdigit()
                        and z_s[6:].isascii()
                        and z_s[6:].isdigit()
                    ):
                        z_s = z_s[:5]
                if z_s and z_s.isascii() and z_s.isdigit() and 1 <= int(z_s) <= 99950:
                    z_pad = z_s.zfill(5)
                    bg_zcta = str(cur_bg_zctas[idx] or "")
                    zip_search_done[idx] = True
                    if existing_blocks[idx]:
                        from microcosm.geo.countries.us import (
                            _unpopulated_zcta_jurisdictions,
                        )

                        unpop_map = _unpopulated_zcta_jurisdictions(
                            _us_resolver()._spine_path
                        )
                        unpop_cfs = unpop_map.get(int(z_pad), ((), ()))[0]
                        bg_cf_int = (
                            int(existing_blocks[idx][:5])
                            if len(existing_blocks[idx]) >= 5
                            and existing_blocks[idx][:5].isdigit()
                            else 0
                        )
                        if z_pad != bg_zcta and (
                            not bg_zcta
                            or z_pad[:3] == bg_zcta[:3]
                            or (bg_cf_int > 0 and bg_cf_int in unpop_cfs)
                        ):
                            existing_preserved_zips[idx] = z_pad
                    elif existing_territory_sf[idx] or existing_military_code[idx]:
                        existing_preserved_zips[idx] = z_pad
            if all(zip_search_done):
                break
    if "three_digit_zip_code" in simulation.tax_benefit_system.variables and (
        any(existing_territory_sf) or any(existing_military_code)
    ):
        z3_holder = simulation.get_holder("three_digit_zip_code")
        z3_is_input = getattr(z3_holder, "_is_input", None)
        z3_done: list[bool] = [
            not (bool(existing_territory_sf[i]) or bool(existing_military_code[i]))
            or bool(existing_preserved_zips[i])
            for i in range(n_hh)
        ]
        for kp in sorted(
            (kp for kp in z3_holder.get_known_periods() if kp.start <= p_obj.start),
            key=lambda kp: kp.start,
            reverse=True,
        ):
            for idx in range(n_hh):
                if not z3_done[idx] and (
                    (
                        existing_block_source_periods[idx] is not None
                        and kp.start < existing_block_source_periods[idx].start
                    )
                    or (
                        postal_blocked_at_or_before[idx] is not None
                        and kp.start <= postal_blocked_at_or_before[idx]
                    )
                ):
                    z3_done[idx] = True
            if all(z3_done):
                break
            z3_arr = None
            for vb in simulation._get_visible_branch_names():
                cand = z3_holder._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("three_digit_zip_code", vb, kp) in input_keys_pre and (
                    z3_is_input is None or z3_is_input(kp, vb)
                ):
                    z3_arr = cand
                break
            if z3_arr is None:
                continue
            for idx, raw_z3 in enumerate(np.asarray(z3_arr).tolist()[:n_hh]):
                if z3_done[idx]:
                    continue
                if (
                    isinstance(raw_z3, (float, np.floating))
                    and np.isfinite(raw_z3)
                    and float(raw_z3).is_integer()
                ):
                    z3_s = str(int(raw_z3))
                else:
                    z3_s = _clean_geo_str(raw_z3)
                if z3_s and z3_s.isascii() and z3_s.isdigit() and 1 <= int(z3_s) <= 999:
                    existing_preserved_zip3s[idx] = z3_s.zfill(3)
                    z3_done[idx] = True

    has_explicit_bg_at_p = any(
        ("block_geoid", kb, p_obj) in input_keys_pre for kb in visible_branches_now
    )
    resolved_list: list[ResolvedGeography] = []
    inferred_indices: set[int] = set()
    edited_indices: set[int] = set()
    preserved_anchor_indices: set[int] = set()
    sentinel_edited_indices: set[int] = set()
    for idx, v in enumerate(vals):
        cur_bg = existing_blocks[idx] if idx < len(existing_blocks) else ""
        cur_cf = existing_county_fips[idx] if idx < len(existing_county_fips) else ""
        cur_place = existing_place_fips[idx] if idx < len(existing_place_fips) else ""
        cur_terr_sf = (
            existing_territory_sf[idx] if idx < len(existing_territory_sf) else 0
        )
        cur_sf = existing_state_fips[idx] if idx < len(existing_state_fips) else 0
        cur_pz = (
            existing_preserved_zips[idx] if idx < len(existing_preserved_zips) else ""
        )
        cur_pz3 = (
            existing_preserved_zip3s[idx] if idx < len(existing_preserved_zip3s) else ""
        )
        cur_mil = (
            existing_military_code[idx] if idx < len(existing_military_code) else ""
        )

        def _postal_extras() -> dict[str, Any]:
            extras: dict[str, Any] = {}
            if cur_pz and variable_name not in ("zip_code", "zcta"):
                extras["zip_code"] = cur_pz
            elif (
                cur_pz3
                and not cur_pz
                and variable_name not in ("zip_code", "zcta", "three_digit_zip_code")
            ):
                extras["three_digit_zip_code"] = cur_pz3
            return extras

        is_sentinel_v = v is None or (
            isinstance(v, (str, bytes))
            and not (v.decode("utf-8") if isinstance(v, bytes) else v).strip()
        )
        if not is_sentinel_v and not isinstance(v, (str, bytes, bool, np.bool_)):
            try:
                import pandas as pd

                if bool(pd.isna(v)):
                    is_sentinel_v = True
            except (TypeError, ValueError):
                pass
        if not is_sentinel_v and not isinstance(v, (bool, np.bool_)):
            if (
                isinstance(v, (float, np.floating))
                and np.isfinite(v)
                and float(v).is_integer()
            ):
                s_sent = str(int(v))
            else:
                s_sent = (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
                if "." in s_sent:
                    lead_s, _, frac_s = s_sent.partition(".")
                    if (
                        lead_s.isascii()
                        and lead_s.isdigit()
                        and frac_s
                        and set(frac_s) == {"0"}
                    ):
                        s_sent = lead_s
            s_sent_upper = s_sent.upper()
            s_sent_lower = s_sent.lower()
            is_na_text = s_sent_lower in ("<na>", "nan", "none")
            if is_na_text and variable_name in (
                "block_geoid",
                "county_fips",
                "tract_geoid",
                "place_fips",
                "puma",
                "cbsa_code",
                "school_district",
                "congressional_district_geoid",
                "zip_code",
                "zcta",
                "three_digit_zip_code",
                "county",
                "county_str",
                "sldu",
                "sldl",
            ):
                is_sentinel_v = True
            elif variable_name == "block_geoid" and (
                s_sent_upper == "UNKNOWN" or s_sent in ("0", "000000000000000")
            ):
                is_sentinel_v = True
            elif variable_name == "county_fips" and (
                s_sent_upper == "UNKNOWN" or not _clean_county_fips_cell(v)
            ):
                is_sentinel_v = True
            elif variable_name == "tract_geoid" and (
                s_sent_upper == "UNKNOWN" or s_sent in ("0", "00000000000")
            ):
                is_sentinel_v = True
            elif variable_name in ("place_fips", "puma", "cbsa_code") and (
                s_sent_upper == "UNKNOWN" or s_sent in ("0", "000", "00000")
            ):
                is_sentinel_v = True
            elif variable_name == "school_district" and (
                s_sent_upper == "UNKNOWN" or s_sent in ("0", "00000", "0000000")
            ):
                is_sentinel_v = True
            elif variable_name == "congressional_district_geoid" and (
                s_sent_upper == "UNKNOWN"
                or (s_sent.isascii() and s_sent.isdigit() and int(s_sent) == 0)
            ):
                is_sentinel_v = True
        if not is_sentinel_v and variable_name in GEOGRAPHY_CONSTRAINT_VARIABLES:
            from microcosm.geo.countries.us import _normalize_us_constraints

            try:
                if not _normalize_us_constraints(
                    {variable_name: decode_us_enum_value(variable_name, v)},
                    county_resolver=_us_resolver()._county_resolver,
                ):
                    is_sentinel_v = True
            except Exception:
                pass

        if is_sentinel_v:
            if idx in prev_inferred_y or not has_explicit_bg_at_p:
                inferred_indices.add(idx)
            if cur_bg:
                res_keep = resolve_block_geoid({"block_geoid": cur_bg})
                if cur_pz:
                    res_keep = ResolvedGeography(
                        block_geoid=res_keep.block_geoid,
                        state_fips=res_keep.state_fips,
                        county_fips=res_keep.county_fips,
                        is_outlying_territory=res_keep.is_outlying_territory,
                        preserved_zip_code=cur_pz,
                    )
                resolved_list.append(res_keep)
                continue
            if cur_cf in OUTLYING_TERRITORY_COUNTY_FIPS:
                terr_c: dict[str, Any] = {"county_fips": cur_cf}
                if cur_pz:
                    terr_c["zip_code"] = cur_pz
                elif cur_pz3:
                    terr_c["three_digit_zip_code"] = cur_pz3
                try:
                    resolved_list.append(resolve_block_geoid(terr_c))
                except GeographyConflictError:
                    resolved_list.append(resolve_block_geoid({"county_fips": cur_cf}))
                continue
            if cur_terr_sf in OUTLYING_TERRITORY_STATE_FIPS:
                terr_s: dict[str, Any] = {"state_fips": cur_terr_sf}
                if cur_pz:
                    terr_s["zip_code"] = cur_pz
                elif cur_pz3:
                    terr_s["three_digit_zip_code"] = cur_pz3
                try:
                    resolved_list.append(resolve_block_geoid(terr_s))
                except GeographyConflictError:
                    resolved_list.append(
                        resolve_block_geoid({"state_fips": cur_terr_sf})
                    )
                continue
            if cur_mil:
                mil_s: dict[str, Any] = {"state_code": cur_mil}
                if cur_pz:
                    mil_s["zip_code"] = cur_pz
                elif cur_pz3:
                    mil_s["three_digit_zip_code"] = cur_pz3
                try:
                    resolved_list.append(resolve_block_geoid(mil_s))
                except GeographyConflictError:
                    resolved_list.append(resolve_block_geoid({"state_code": cur_mil}))
                continue
            if cur_cf:
                if (
                    1 <= len(cur_cf) <= 3
                    and cur_cf.isascii()
                    and cur_cf.isdigit()
                    and cur_sf > 0
                ):
                    cur_cf = f"{cur_sf:02d}{int(cur_cf):03d}"
                if len(cur_cf) == 5 and cur_cf.isascii() and cur_cf.isdigit():
                    # Untouched row without an existing block anchor (e.g. county-only
                    # dataset row like Westchester 36119): keep unanchored rather than
                    # inventing a sub-county block (e.g. Yonkers).
                    sf_cf = int(cur_cf[:2])
                    resolved_list.append(
                        ResolvedGeography(
                            block_geoid="",
                            state_fips=sf_cf,
                            state_code=STATE_FIPS_TO_CODE.get(sf_cf, ""),
                            county_fips=cur_cf,
                            preserved_zip_code=cur_pz,
                            preserved_zip3_code=cur_pz3,
                        )
                    )
                    continue
            if cur_sf:
                resolved_list.append(
                    ResolvedGeography(
                        block_geoid="",
                        state_fips=cur_sf,
                        state_code=STATE_FIPS_TO_CODE.get(cur_sf, ""),
                        county_fips="",
                        preserved_zip_code=cur_pz,
                        preserved_zip3_code=cur_pz3,
                    )
                )
                continue
            resolved_list.append(
                ResolvedGeography(
                    block_geoid="",
                    state_fips=None,
                    state_code="",
                    county_fips="",
                    preserved_zip_code=cur_pz,
                    preserved_zip3_code=cur_pz3,
                )
            )
            continue
        else:
            edited_indices.add(idx)
            if (
                variable_name not in _COARSE_US_GEO_KEYS
                and is_coarse_us_geo_constraints({variable_name: v})
            ):
                sentinel_edited_indices.add(idx)
            if (
                variable_name == "state_fips"
                and cur_mil
                and not cur_bg
                and not cur_cf
                and not cur_sf
                and not isinstance(v, (bool, np.bool_))
            ):
                _is_zero_sf = (
                    (isinstance(v, (int, np.integer)) and int(v) == 0)
                    or (
                        isinstance(v, (float, np.floating))
                        and np.isfinite(v)
                        and float(v).is_integer()
                        and int(v) == 0
                    )
                    or (
                        isinstance(v, (str, bytes))
                        and (v.decode("utf-8") if isinstance(v, bytes) else v)
                        .strip()
                        .isdigit()
                        and int(
                            (v.decode("utf-8") if isinstance(v, bytes) else v).strip()
                        )
                        == 0
                    )
                )
                if _is_zero_sf:
                    mil_sf_c: dict[str, Any] = {
                        "state_code": cur_mil,
                        "state_fips": 0,
                        **_postal_extras(),
                    }
                    try:
                        resolved_list.append(resolve_block_geoid(mil_sf_c))
                    except GeographyConflictError:
                        resolved_list.append(
                            resolve_block_geoid(
                                {"state_code": cur_mil, "state_fips": 0}
                            )
                        )
                    continue
        if variable_name == "block_geoid" and cur_bg and cur_pz:
            res_new_bg = resolve_block_geoid({"block_geoid": v})
            if res_new_bg.block_geoid == cur_bg:
                try:
                    resolved_list.append(
                        resolve_block_geoid({"block_geoid": cur_bg, "zip_code": cur_pz})
                    )
                    continue
                except GeographyConflictError:
                    pass
            resolved_list.append(res_new_bg)
            continue
        if variable_name != "block_geoid" and cur_bg:
            try:
                compat_constraints: dict[str, Any] = {
                    "block_geoid": cur_bg,
                    variable_name: v,
                }
                if cur_pz and variable_name not in ("zip_code", "zcta"):
                    compat_constraints["zip_code"] = cur_pz
                resolved_list.append(resolve_block_geoid(compat_constraints))
                preserved_anchor_indices.add(idx)
                continue
            except GeographyConflictError:
                pass
        if (
            not cur_bg
            and cur_cf
            and variable_name
            not in ("block_geoid", "county_fips", "county", "county_str")
        ):
            norm_cur_cf = cur_cf
            if (
                1 <= len(norm_cur_cf) <= 3
                and norm_cur_cf.isascii()
                and norm_cur_cf.isdigit()
                and cur_sf > 0
            ):
                norm_cur_cf = f"{cur_sf:02d}{int(norm_cur_cf):03d}"
            if (
                len(norm_cur_cf) == 5
                and norm_cur_cf.isascii()
                and norm_cur_cf.isdigit()
            ):
                place_allowed = bool(cur_place) and variable_name not in (
                    "place_fips",
                    "in_nyc",
                    "in_yonkers",
                )
                if (
                    variable_name
                    in ("state_fips", "state_code", "state_name", "state_code_str")
                    and not cur_place
                    and not _postal_extras()
                ):
                    try:
                        resolve_block_geoid(
                            {"county_fips": norm_cur_cf, variable_name: v}
                        )
                    except GeographyConflictError:
                        pass
                    else:
                        sf_unanch = int(norm_cur_cf[:2])
                        resolved_list.append(
                            ResolvedGeography(
                                block_geoid="",
                                state_fips=sf_unanch,
                                state_code=STATE_FIPS_TO_CODE.get(sf_unanch, ""),
                                county_fips=norm_cur_cf,
                                is_outlying_territory=(
                                    sf_unanch in OUTLYING_TERRITORY_STATE_FIPS
                                ),
                            )
                        )
                        continue
                candidates_unanchored: list[dict[str, Any]] = []
                if place_allowed:
                    if _postal_extras():
                        candidates_unanchored.append(
                            {
                                "county_fips": norm_cur_cf,
                                "place_fips": cur_place,
                                variable_name: v,
                                **_postal_extras(),
                            }
                        )
                    candidates_unanchored.append(
                        {
                            "county_fips": norm_cur_cf,
                            "place_fips": cur_place,
                            variable_name: v,
                        }
                    )
                if _postal_extras():
                    candidates_unanchored.append(
                        {
                            "county_fips": norm_cur_cf,
                            variable_name: v,
                            **_postal_extras(),
                        }
                    )
                candidates_unanchored.append(
                    {"county_fips": norm_cur_cf, variable_name: v}
                )
                matched_unanchored = False
                for cand_dict in candidates_unanchored:
                    try:
                        resolved_list.append(resolve_block_geoid(cand_dict))
                        matched_unanchored = True
                        break
                    except GeographyConflictError:
                        continue
                if matched_unanchored:
                    continue
        if (
            not cur_bg
            and not cur_cf
            and cur_place
            and variable_name
            not in ("block_geoid", "place_fips", "in_nyc", "in_yonkers")
        ):
            place_cands = (
                [
                    {"place_fips": cur_place, variable_name: v, **_postal_extras()},
                    {"place_fips": cur_place, variable_name: v},
                ]
                if _postal_extras()
                else [{"place_fips": cur_place, variable_name: v}]
            )
            matched_pl = False
            for cand_dict in place_cands:
                try:
                    resolved_list.append(resolve_block_geoid(cand_dict))
                    matched_pl = True
                    break
                except GeographyConflictError:
                    continue
            if matched_pl:
                continue
        if cur_terr_sf in OUTLYING_TERRITORY_STATE_FIPS:
            try:
                resolved_list.append(
                    resolve_block_geoid(
                        {
                            "state_fips": cur_terr_sf,
                            variable_name: v,
                            **_postal_extras(),
                        }
                    )
                )
                continue
            except GeographyConflictError:
                if _postal_extras():
                    try:
                        resolved_list.append(
                            resolve_block_geoid(
                                {"state_fips": cur_terr_sf, variable_name: v}
                            )
                        )
                        continue
                    except GeographyConflictError:
                        pass
        cur_mil_code = (
            existing_military_code[idx] if idx < len(existing_military_code) else ""
        )
        if (
            not cur_bg
            and cur_mil_code in SUPPORTED_PASSTHROUGH_STATE_CODES
            and (
                variable_name
                not in ("state_code_str", "state_code", "state_name", "state_fips")
                or _canon_state_code_for_scoping(str(v)) == cur_mil_code
                or (variable_name == "state_fips" and str(v).strip() in ("0", "0.0"))
            )
        ):
            try:
                resolved_list.append(
                    resolve_block_geoid(
                        {
                            "state_code_str": cur_mil_code,
                            variable_name: v,
                            **_postal_extras(),
                        }
                    )
                )
                continue
            except GeographyConflictError:
                if _postal_extras():
                    try:
                        resolved_list.append(
                            resolve_block_geoid(
                                {"state_code_str": cur_mil_code, variable_name: v}
                            )
                        )
                        continue
                    except GeographyConflictError:
                        pass
        # When editing a sub-state variable (e.g. cross-state ZIP 89439 or
        # multi-state non-ZCTA ZIP 84048) on a household with an explicit
        # existing state/county, preserve the compatible county or state rather
        # than dropping it to a lexicographically earlier state or raising
        # multi-state ambiguity.
        is_pure_default_ca = (
            idx in prev_inferred_y
            and cur_bg == default_ca_block_geoid()
            and existing_block_source_periods[idx] is None
            and not cur_sf
        )
        if not is_pure_default_ca and variable_name not in (
            "block_geoid",
            "state_fips",
            "state_code",
            "state_name",
            "state_code_str",
        ):
            eff_sf = (
                int(cur_bg[:2])
                if len(cur_bg) >= 2 and cur_bg[:2].isdigit()
                else (
                    cur_sf
                    if cur_sf > 0
                    else (
                        int(cur_cf[:2])
                        if len(cur_cf) == 5 and cur_cf.isascii() and cur_cf.isdigit()
                        else 0
                    )
                )
            )
            eff_cf = cur_bg[:5] if len(cur_bg) >= 5 and cur_bg[:5].isdigit() else ""
            matched_parent = False
            if eff_cf and variable_name not in ("county_fips", "county", "county_str"):
                try:
                    resolved_list.append(
                        resolve_block_geoid({"county_fips": eff_cf, variable_name: v})
                    )
                    matched_parent = True
                except GeographyConflictError:
                    pass
            if not matched_parent and eff_sf > 0:
                v_for_parent = v
                if variable_name == "county_fips":
                    cf_clean_v = _clean_county_fips_cell(v)
                    if (
                        1 <= len(cf_clean_v) <= 3
                        and cf_clean_v.isascii()
                        and cf_clean_v.isdigit()
                        and int(cf_clean_v) > 0
                    ):
                        v_for_parent = f"{eff_sf:02d}{int(cf_clean_v):03d}"
                try:
                    resolved_list.append(
                        resolve_block_geoid(
                            {"state_fips": eff_sf, variable_name: v_for_parent}
                        )
                    )
                    matched_parent = True
                except GeographyConflictError:
                    pass
            if matched_parent:
                continue
        resolved_list.append(resolve_block_geoid({variable_name: v}))

    # Capture raw non-text county_fips inputs on UNTOUCHED rows at p_obj so a
    # partial county/block edit (e.g. ["04013", None] on [4013, 48113]) clears
    # only the edited row's SPM type restriction without clearing untouched rows.
    raw_cf_at_p_arr = _explicit_pre_array("county_fips", cf_holder, p_obj)
    untouched_non_text_cf: dict[int, Any] = {}
    if raw_cf_at_p_arr is not None and raw_cf_at_p_arr.dtype.kind not in "SU":
        for idx, raw_existing in enumerate(np.asarray(raw_cf_at_p_arr).tolist()[:n_hh]):
            if (
                idx not in edited_indices
                and raw_existing is not None
                and not isinstance(raw_existing, (str, bytes))
            ):
                untouched_non_text_cf[idx] = raw_existing
    if variable_name == "county_fips" and untouched_non_text_cf:
        preserve_county_fips = True

    preserved_county_fips_values = (
        [
            (
                untouched_non_text_cf[i]
                if (i not in edited_indices and i in untouched_non_text_cf)
                else (
                    r.county_fips
                    if (
                        i not in edited_indices
                        or len(_clean_county_fips_cell(raw_v)) < 4
                    )
                    else raw_v
                )
            )
            for i, (raw_v, r) in enumerate(zip(vals, resolved_list))
        ]
        if preserve_county_fips
        else None
    )
    return {
        "variable_name": variable_name,
        "year_str": y_str,
        "period": p_obj,
        "resolved_list": resolved_list,
        "inferred_indices": inferred_indices,
        "edited_indices": edited_indices,
        "preserved_anchor_indices": preserved_anchor_indices,
        "sentinel_edited_indices": sentinel_edited_indices,
        "preserve_county_fips": preserve_county_fips,
        "preserved_county_fips_values": preserved_county_fips_values,
        "untouched_non_text_cf": untouched_non_text_cf,
    }


def apply_post_init_geography_input(
    simulation,
    super_set_input,
    prepared: dict[str, Any] | None,
) -> None:
    """Apply resolved anchor, propagate into inferred future carry slots, and
    invalidate stale calculated caches >= period on the current branch only.
    """
    if prepared is None:
        return
    from policyengine_core import periods as pe_periods
    from policyengine_core.periods import ETERNITY
    from policyengine_us.tools.period_branch import _input_keys, delete_input_values

    y_str = prepared["year_str"]
    p_obj = prepared["period"]
    resolved_list: list[ResolvedGeography] = prepared["resolved_list"]
    preserve_county_fips: bool = prepared.get("preserve_county_fips", False)
    branch = simulation.branch_name
    visible_branches = set(simulation._get_visible_branch_names())
    ancestor_branches = visible_branches - {branch}
    n_hh = len(resolved_list)

    simulation._syncing_geo_input = True
    try:
        blocks = np.array([r.block_geoid for r in resolved_list], dtype=str)
        super_set_input("block_geoid", y_str, blocks)
        any_territory = any(r.is_outlying_territory for r in resolved_list)
        any_unanchored = any(not r.block_geoid for r in resolved_list)
        any_military = any(
            r.state_code in SUPPORTED_PASSTHROUGH_STATE_CODES for r in resolved_list
        )
        any_unanchored_county = any(
            not r.block_geoid and bool(r.county_fips) for r in resolved_list
        )
        sf_vals = np.array(
            [r.state_fips if r.state_fips is not None else 6 for r in resolved_list],
            dtype=np.int32,
        )
        cf_vals = np.array([r.county_fips for r in resolved_list], dtype=str)
        preserved_non_text_for_spm: list[Any] = []
        preserved_untyped_entries: dict[tuple[int, Any], Any] = {}
        if any_territory or any_unanchored:
            super_set_input("state_fips", y_str, sf_vals)
            if any_military:
                super_set_input(
                    "state_code_str",
                    y_str,
                    np.array(
                        [
                            r.state_code
                            or (
                                STATE_FIPS_TO_CODE.get(int(r.state_fips), "")
                                if r.state_fips is not None
                                else ""
                            )
                            for r in resolved_list
                        ],
                        dtype=str,
                    ),
                )
            if any_unanchored_county and not preserve_county_fips:
                if prepared.get("variable_name") not in (
                    "county_fips",
                    "county",
                    "county_str",
                    "block_geoid",
                    "tract_geoid",
                ):
                    existing_cf_post = (
                        simulation.get_holder("county_fips")._get_array_from_storage(
                            p_obj, branch
                        )
                        if "county_fips" in simulation.tax_benefit_system.variables
                        else None
                    )
                    if (
                        existing_cf_post is not None
                        and existing_cf_post.dtype.kind not in "SU"
                    ):
                        for idx_c, raw_c in enumerate(
                            np.asarray(existing_cf_post).tolist()[:n_hh]
                        ):
                            if (
                                raw_c is not None
                                and not isinstance(raw_c, (str, bytes))
                                and not (isinstance(raw_c, float) and raw_c != raw_c)
                                and _clean_county_fips_cell(raw_c) == cf_vals[idx_c]
                            ):
                                preserved_non_text_for_spm.append(raw_c)
                    provider_pre = getattr(
                        simulation.tax_benefit_system, "spm_forecast_provider", None
                    )
                    untyped_pre = getattr(provider_pre, "_untyped_counties", None)
                    if isinstance(untyped_pre, dict) and y_str.isdigit():
                        year_int_pre = int(y_str)
                        cf_val_set = set(cf_vals.tolist())
                        for u_key, u_val in list(untyped_pre.items()):
                            if (
                                u_key[0] == year_int_pre
                                and _clean_county_fips_cell(u_key[1]) in cf_val_set
                            ):
                                preserved_untyped_entries[u_key] = u_val
                super_set_input("county_fips", y_str, cf_vals)
        any_preserved_zip = any(bool(r.preserved_zip_code) for r in resolved_list)
        zctas_post = (
            lookup_blocks(blocks).zcta.tolist()
            if (
                any_preserved_zip
                or any(
                    bool(r.preserved_zip3_code) and not r.preserved_zip_code
                    for r in resolved_list
                )
            )
            else None
        )
        if any_preserved_zip and zctas_post is not None:
            super_set_input(
                "zip_code",
                y_str,
                np.array(
                    [
                        r.preserved_zip_code or str(z or "")
                        for r, z in zip(resolved_list, zctas_post)
                    ],
                    dtype=str,
                ),
            )
        any_preserved_zip3 = any(
            bool(r.preserved_zip3_code) and not r.preserved_zip_code
            for r in resolved_list
        )
        if any_preserved_zip3 and zctas_post is not None:
            super_set_input(
                "three_digit_zip_code",
                y_str,
                np.array(
                    [
                        r.preserved_zip3_code
                        or (
                            (r.preserved_zip_code or str(z or ""))[:3]
                            if len(r.preserved_zip_code or str(z or "")) >= 3
                            else ""
                        )
                        for r, z in zip(resolved_list, zctas_post)
                    ],
                    dtype=str,
                ),
            )
        keep = (
            {"block_geoid"}
            | ({"state_fips"} if (any_territory or any_unanchored) else set())
            | ({"state_code_str"} if any_military else set())
            | (
                {"county_fips"}
                if (any_unanchored_county or preserve_county_fips)
                else set()
            )
            | ({"zip_code"} if any_preserved_zip else set())
            | ({"three_digit_zip_code"} if any_preserved_zip3 else set())
        )
        derived_vars = [
            v
            for v in GEOGRAPHY_CONSTRAINT_VARIABLES
            if v != "block_geoid" and v in simulation.tax_benefit_system.variables
        ]
        _, _, idx_to_fips = _county_lookup_tables()
        fips_to_county_idx: dict[str, int] = {}
        for c_idx, c_fips in idx_to_fips.items():
            fips_to_county_idx.setdefault(c_fips, c_idx)

        shadow_vars: list[str] = []
        for var_to_clear in GEOGRAPHY_CONSTRAINT_VARIABLES:
            if var_to_clear in keep:
                continue
            if var_to_clear not in simulation.tax_benefit_system.variables:
                continue
            holder = simulation.get_holder(var_to_clear)
            # Only delete inputs on THIS branch — never mutate parent branches!
            delete_input_values(holder, p_obj, branch_name=branch)
            # If an ancestor branch holds an explicit input for this derived
            # variable at p_obj, shadow it on THIS branch so parent stays
            # untouched while this branch reads its updated geography!
            if ancestor_branches and any(
                holder._get_array_from_storage(p_obj, ab) is not None
                for ab in ancestor_branches
            ):
                shadow_vars.append(var_to_clear)
        if shadow_vars:
            _patch_us_derived_columns_for_rows(
                simulation,
                p_obj,
                blocks.tolist(),
                np.ones(n_hh, dtype=bool),
                derived_vars=shadow_vars,
                fips_to_county_idx=fips_to_county_idx,
                super_set_input=super_set_input,
                explicit_sf=sf_vals,
                explicit_cf=cf_vals,
                explicit_state_codes=[r.state_code for r in resolved_list],
                preserved_zips=(
                    [r.preserved_zip_code for r in resolved_list]
                    if any_preserved_zip
                    else None
                ),
                preserved_zip3s=(
                    [r.preserved_zip3_code for r in resolved_list]
                    if any_preserved_zip3
                    else None
                ),
            )
            keep.update(shadow_vars)

        # Propagate edited rows into future years whose anchors were inferred
        # by carry-forward OR left blank "" while another household supplied
        # that year, stopping at any explicit non-empty future input or move
        # barrier (and never treating a calculated cache as an explicit input!).
        input_keys_now = _input_keys(simulation)
        visible_branch_list = list(simulation._get_visible_branch_names())

        def _explicit_input_array(var_name: str, target_period):
            if var_name not in simulation.tax_benefit_system.variables:
                return None
            h = simulation.get_holder(var_name)
            h_is_inp = getattr(h, "_is_input", None)
            for vb in visible_branch_list:
                cand = h._get_array_from_storage(target_period, vb)
                if cand is None:
                    continue
                if (var_name, vb, target_period) in input_keys_now and (
                    h_is_inp is None or h_is_inp(target_period, vb)
                ):
                    return cand
                break
            return None

        raw_slots = getattr(simulation, "_inferred_geo_slots", None) or {}
        inferred_slots = {k: set(v) for k, v in raw_slots.items()}
        raw_barriers = getattr(simulation, "_geo_barrier_slots", None) or {}
        barrier_slots = {k: set(v) for k, v in raw_barriers.items()}
        raw_explicit_moves = getattr(simulation, "_explicit_move_slots", None) or {}
        explicit_move_slots = {k: set(v) for k, v in raw_explicit_moves.items()}
        raw_inherited_outlying = (
            getattr(simulation, "_inherited_outlying_substate_slots", None) or {}
        )
        inherited_outlying_slots = {
            k: set(v) for k, v in raw_inherited_outlying.items()
        }
        edited_indices: set[int] = set(
            prepared.get("edited_indices")
            if prepared.get("edited_indices") is not None
            else range(n_hh)
        )
        anchored_edited_indices = {
            i
            for i in edited_indices
            if i < len(resolved_list) and bool(resolved_list[i].block_geoid)
        }
        unanchored_edited_indices = {
            i
            for i in edited_indices
            if i < len(resolved_list) and not resolved_list[i].block_geoid
        }
        if y_str in barrier_slots:
            remaining_barriers_y = barrier_slots[y_str] - anchored_edited_indices
            if remaining_barriers_y:
                barrier_slots[y_str] = remaining_barriers_y
            else:
                barrier_slots.pop(y_str, None)
        if y_str in explicit_move_slots:
            remaining_moves_y = explicit_move_slots[y_str] - anchored_edited_indices
            if remaining_moves_y:
                explicit_move_slots[y_str] = remaining_moves_y
            else:
                explicit_move_slots.pop(y_str, None)
        pre_edit_inferred_y = set(inferred_slots.get(y_str, ()))
        inferred_indices: set[int] = set(prepared.get("inferred_indices") or ())
        if inferred_indices:
            inferred_slots[y_str] = inferred_indices
        else:
            inferred_slots.pop(y_str, None)
        simulation._inferred_geo_slots = inferred_slots
        var_name_post = prepared.get("variable_name", "")
        is_state_only_edit_var = var_name_post in (
            "state_fips",
            "state_code",
            "state_name",
            "state_code_str",
        )
        inherited_outlying_changed = False
        if not is_state_only_edit_var:
            if y_str in inherited_outlying_slots:
                remaining_inh_y = inherited_outlying_slots[y_str] - edited_indices
                if remaining_inh_y != inherited_outlying_slots[y_str]:
                    inherited_outlying_changed = True
                if remaining_inh_y:
                    inherited_outlying_slots[y_str] = remaining_inh_y
                else:
                    inherited_outlying_slots.pop(y_str, None)
        else:
            for idx_inh in edited_indices:
                if idx_inh >= len(resolved_list):
                    continue
                r_inh = resolved_list[idx_inh]
                if not r_inh.is_outlying_territory:
                    if y_str in inherited_outlying_slots and (
                        idx_inh in inherited_outlying_slots[y_str]
                    ):
                        inherited_outlying_slots[y_str].discard(idx_inh)
                        inherited_outlying_changed = True
                        if not inherited_outlying_slots[y_str]:
                            inherited_outlying_slots.pop(y_str, None)
                elif idx_inh in pre_edit_inferred_y or (
                    not r_inh.county_fips
                    and not r_inh.preserved_zip_code
                    and not r_inh.preserved_zip3_code
                ):
                    slot_set = inherited_outlying_slots.setdefault(y_str, set())
                    if idx_inh not in slot_set:
                        slot_set.add(idx_inh)
                        inherited_outlying_changed = True
        if inherited_outlying_changed:
            simulation._inherited_outlying_substate_slots = inherited_outlying_slots
        unanchored_move_indices = {
            i
            for i in unanchored_edited_indices
            if not (
                is_state_only_edit_var and i in inherited_outlying_slots.get(y_str, ())
            )
        }
        if unanchored_move_indices:
            explicit_move_slots.setdefault(y_str, set()).update(unanchored_move_indices)
        orig_coarse_slots = {
            k: set(v)
            for k, v in (getattr(simulation, "_coarse_geo_slots", None) or {}).items()
        }

        def _orig_coarse_at(yr_s: str) -> set[int]:
            if yr_s in orig_coarse_slots:
                return set(orig_coarse_slots[yr_s])
            if yr_s.isdigit():
                yr_i = int(yr_s)
                prior_c = sorted(
                    (int(k), k)
                    for k in orig_coarse_slots
                    if k.isdigit() and int(k) <= yr_i
                )
                if prior_c:
                    return set(orig_coarse_slots[prior_c[-1][1]])
            return set(orig_coarse_slots.get("__scalar__", ()))

        coarse_slots_post = {k: set(v) for k, v in orig_coarse_slots.items()}
        if edited_indices:
            if y_str not in coarse_slots_post:
                seed_coarse: set[int] = set()
                if y_str.isdigit():
                    req_y_int = int(y_str)
                    prior_years = sorted(
                        (int(k), k)
                        for k in coarse_slots_post
                        if k.isdigit() and int(k) < req_y_int
                    )
                    if prior_years:
                        seed_coarse = set(coarse_slots_post[prior_years[-1][1]])
                    elif "__scalar__" in coarse_slots_post:
                        seed_coarse = set(coarse_slots_post["__scalar__"])
                elif "__scalar__" in coarse_slots_post:
                    seed_coarse = set(coarse_slots_post["__scalar__"])
                coarse_slots_post[y_str] = seed_coarse
            preserved_anchor_indices: set[int] = set(
                prepared.get("preserved_anchor_indices") or ()
            )
            sentinel_edited_indices: set[int] = set(
                prepared.get("sentinel_edited_indices") or ()
            )
            if prepared["variable_name"] not in _COARSE_US_GEO_KEYS:
                coarse_slots_post[y_str] -= edited_indices - sentinel_edited_indices
            else:
                coarse_slots_post[y_str].update(
                    edited_indices - preserved_anchor_indices - sentinel_edited_indices
                )
        simulation._coarse_geo_slots = coarse_slots_post
        simulation._geo_barrier_slots = barrier_slots
        simulation._explicit_move_slots = explicit_move_slots
        if edited_indices:
            raw_ds_c = getattr(simulation, "_dataset_year_geo_constraints", None) or {}
            if y_str in raw_ds_c:
                ds_c_copy = {
                    k: {rk: dict(rv) for rk, rv in v.items()}
                    for k, v in raw_ds_c.items()
                }
                for idx in edited_indices:
                    ds_c_copy[y_str].pop(idx, None)
                if not ds_c_copy[y_str]:
                    ds_c_copy.pop(y_str, None)
                simulation._dataset_year_geo_constraints = ds_c_copy
            raw_cc = getattr(simulation, "_coarse_geo_constraints", None) or {}
            if y_str in raw_cc:
                cc_copy = {
                    k: {rk: dict(rv) for rk, rv in v.items()} for k, v in raw_cc.items()
                }
                for idx in edited_indices:
                    cc_copy[y_str].pop(idx, None)
                if not cc_copy[y_str]:
                    cc_copy.pop(y_str, None)
                simulation._coarse_geo_constraints = cc_copy
        future_kp_sources = []
        for fut_var in (
            "block_geoid",
            "state_fips",
            "county_fips",
            "county",
            "county_str",
            "state_code",
            "state_name",
            "state_code_str",
        ):
            if fut_var not in simulation.tax_benefit_system.variables:
                continue
            fut_h = simulation.get_holder(fut_var)
            for kp in fut_h.get_known_periods():
                if kp.start <= p_obj.start:
                    continue
                if _explicit_input_array(fut_var, kp) is not None:
                    future_kp_sources.append(kp)
        future_years = sorted(
            {
                _period_to_year_str(kp)
                for kp in future_kp_sources
                if kp.start > p_obj.start and _period_to_year_str(kp) is not None
            }
            | {fy for fy in inferred_slots if fy > y_str}
            | {fy for fy in barrier_slots if fy > y_str}
            | {fy for fy in explicit_move_slots if fy > y_str}
        )
        active_rows = set(range(n_hh))
        stopped_cf_rows: set[int] = set()
        inherited_chain_rows: dict[int, tuple[int, str, bool]] = {}

        for fy in future_years:
            fy_period = pe_periods.period(fy)
            inferred_in_fy = inferred_slots.get(fy, set())
            barrier_in_fy = barrier_slots.get(fy, set())
            explicit_move_in_fy = explicit_move_slots.get(fy, set())
            bg_fy_arr = _explicit_input_array("block_geoid", fy_period)
            sf_fy_arr = _explicit_input_array("state_fips", fy_period)
            is_bg_input = bg_fy_arr is not None
            is_sf_input = sf_fy_arr is not None
            if bg_fy_arr is not None:
                cur_fy_bgs = [
                    _clean_geo_str(v) for v in np.asarray(bg_fy_arr).tolist()[:n_hh]
                ]
            else:
                cur_fy_bgs = [""] * n_hh

            # Always inspect explicit future legacy state/county inputs at fy
            # BEFORE carrying into any blank/inferred block slot (even when
            # another household supplied an explicit block_geoid in a mixed
            # column!) so an earlier edit never overwrites a later move.
            sf_fy_list = (
                np.asarray(sf_fy_arr).tolist()[:n_hh] if sf_fy_arr is not None else None
            )
            cf_fy_h = (
                simulation.get_holder("county_fips")
                if "county_fips" in simulation.tax_benefit_system.variables
                else None
            )
            cf_fy_raw = _explicit_input_array("county_fips", fy_period)
            cf_fy_list = (
                [
                    _clean_county_fips_cell(v)
                    for v in np.asarray(cf_fy_raw).tolist()[:n_hh]
                ]
                if cf_fy_raw is not None
                else None
            )
            inferred_cf_slots = dict(
                getattr(simulation, "_inferred_cf_slots", None) or {}
            )
            fy_inf_cf = set(inferred_cf_slots.get(fy, set()))

            def _sf_matches_row(row_i: int) -> bool:
                if sf_fy_list is None or row_i >= len(sf_fy_list):
                    return True
                return resolved_list[row_i].state_fips is not None and int(
                    sf_fy_list[row_i]
                ) == int(resolved_list[row_i].state_fips)

            fy_explicit_cf_alt: list[str] = [""] * n_hh
            c_fy_arr = _explicit_input_array("county", fy_period)
            if c_fy_arr is not None:
                for i_c, cf_v in enumerate(
                    county_enum_to_fips(np.asarray(c_fy_arr)).tolist()[:n_hh]
                ):
                    if cf_v:
                        fy_explicit_cf_alt[i_c] = str(cf_v)
            cs_fy_arr = _explicit_input_array("county_str", fy_period)
            if cs_fy_arr is not None:
                n2f_fy, v2f_fy, _ = _county_lookup_tables()
                for i_c, raw_cs in enumerate(np.asarray(cs_fy_arr).tolist()[:n_hh]):
                    if fy_explicit_cf_alt[i_c] or raw_cs is None:
                        continue
                    cs_s = (
                        (
                            raw_cs.decode("utf-8")
                            if isinstance(raw_cs, bytes)
                            else str(raw_cs)
                        )
                        .strip()
                        .upper()
                    )
                    cf_m = n2f_fy.get(cs_s) or v2f_fy.get(cs_s)
                    if cf_m:
                        fy_explicit_cf_alt[i_c] = str(cf_m)
            fy_explicit_sf_alt: list[int] = [0] * n_hh
            from microcosm.geo.countries.us import STATE_FULL_NAME_TO_FIPS

            for sa_v in ("state_code", "state_name", "state_code_str"):
                sa_fy_arr = _explicit_input_array(sa_v, fy_period)
                if sa_fy_arr is None:
                    continue
                sa_fy_vals = (
                    sa_fy_arr.decode_to_str().tolist()
                    if hasattr(sa_fy_arr, "decode_to_str")
                    else np.asarray(sa_fy_arr).tolist()
                )
                for i_s, v_sa in enumerate(sa_fy_vals[:n_hh]):
                    if fy_explicit_sf_alt[i_s] or v_sa is None:
                        continue
                    c_s = (
                        (v_sa.decode("utf-8") if isinstance(v_sa, bytes) else str(v_sa))
                        .strip()
                        .upper()
                    )
                    sf_m = STATE_CODE_TO_FIPS.get(c_s) or STATE_FULL_NAME_TO_FIPS.get(
                        c_s
                    )
                    if sf_m is not None:
                        fy_explicit_sf_alt[i_s] = sf_m

            def _row_has_conflicting_future_move(row_i: int) -> bool:
                if not _sf_matches_row(row_i):
                    return True
                if (
                    fy_explicit_sf_alt[row_i]
                    and resolved_list[row_i].state_fips is not None
                    and fy_explicit_sf_alt[row_i]
                    != int(resolved_list[row_i].state_fips)
                ):
                    return True
                eff_fy_cf = (
                    cf_fy_list[row_i]
                    if (
                        cf_fy_list is not None
                        and row_i < len(cf_fy_list)
                        and cf_fy_list[row_i]
                        and row_i not in fy_inf_cf
                    )
                    else fy_explicit_cf_alt[row_i]
                )
                if (
                    eff_fy_cf
                    and resolved_list[row_i].county_fips
                    and eff_fy_cf != resolved_list[row_i].county_fips
                ):
                    return True
                return False

            carry_rows: set[int] = set()
            mixed_newly_barred: set[int] = set()
            stopped_here: set[int] = set()
            stopped_explicit_fine_rows: set[int] = set()
            cleared_inherited_fy_rows: set[int] = set()
            updated_inherited_fy_rows: set[int] = set()
            scs_fy_arr_pre = _explicit_input_array("state_code_str", fy_period)
            scs_fy_list_pre = (
                [
                    _clean_geo_str(v).upper()
                    for v in np.asarray(scs_fy_arr_pre).tolist()[:n_hh]
                ]
                if scs_fy_arr_pre is not None
                else None
            )
            inherited_fy = inherited_outlying_slots.get(fy, set())
            for chain_idx, (ch_sf, ch_mil, ch_is_clear) in list(
                inherited_chain_rows.items()
            ):
                if (
                    chain_idx in inferred_in_fy
                    and chain_idx not in barrier_in_fy
                    and chain_idx not in explicit_move_in_fy
                ):
                    if ch_is_clear:
                        cleared_inherited_fy_rows.add(chain_idx)
                    else:
                        updated_inherited_fy_rows.add(chain_idx)
                    continue
                if not is_sf_input and not is_bg_input and cf_fy_raw is None:
                    continue
                if chain_idx in inherited_fy and is_sf_input and sf_fy_arr is not None:
                    fy_sf_c = (
                        int(np.asarray(sf_fy_arr).tolist()[chain_idx])
                        if chain_idx < len(np.asarray(sf_fy_arr).tolist())
                        else -1
                    )
                    fy_mil_c = (
                        scs_fy_list_pre[chain_idx]
                        if scs_fy_list_pre is not None
                        and chain_idx < len(scs_fy_list_pre)
                        and scs_fy_list_pre[chain_idx]
                        in SUPPORTED_PASSTHROUGH_STATE_CODES
                        else ""
                    )
                    if fy_sf_c == ch_sf and fy_mil_c == ch_mil:
                        if ch_is_clear:
                            cleared_inherited_fy_rows.add(chain_idx)
                        else:
                            updated_inherited_fy_rows.add(chain_idx)
                        continue
                inherited_chain_rows.pop(chain_idx, None)
            for idx in list(active_rows):
                if idx in barrier_in_fy or idx in explicit_move_in_fy:
                    # Explicit move barrier at fy stops carry on every edit,
                    # even when an intermediate edit temporarily matches fy.
                    active_rows.discard(idx)
                    stopped_cf_rows.add(idx)
                    stopped_here.add(idx)
                    if is_bg_input and bg_fy_arr is not None and not cur_fy_bgs[idx]:
                        mixed_newly_barred.add(idx)
                elif idx in inferred_in_fy:
                    req_c = (
                        (
                            getattr(simulation, "_dataset_year_geo_constraints", None)
                            or {}
                        )
                        .get(fy, {})
                        .get(idx)
                    )
                    if req_c:
                        cand_res = resolved_list[idx]
                        cand_bg = cand_res.block_geoid
                        conflict_req = False
                        if cand_bg:
                            try:
                                resolve_block_geoid({"block_geoid": cand_bg, **req_c})
                            except GeographyConflictError:
                                conflict_req = True
                        elif (
                            set(req_c) == {"state_fips"}
                            and cand_res.state_fips == req_c["state_fips"]
                        ):
                            conflict_req = False
                        else:
                            conflict_req = True
                        if conflict_req:
                            active_rows.discard(idx)
                            stopped_cf_rows.add(idx)
                            stopped_here.add(idx)
                            continue
                    carry_rows.add(idx)
                elif is_bg_input and bg_fy_arr is not None and bool(cur_fy_bgs[idx]):
                    # Explicit non-empty block anchor at fy stops carry for idx.
                    active_rows.discard(idx)
                    stopped_explicit_fine_rows.add(idx)
                elif is_sf_input and sf_fy_arr is not None:
                    # Explicit non-inferred state_fips input (e.g. territory) stops carry.
                    # If fy had inherited outlying county/ZIP from an earlier year on a
                    # state-only repeat, clear it when the edited year changed state or
                    # military theater, or refresh it when the edited year updated
                    # county/ZIP within the same territory/military state.
                    if idx in inherited_fy:
                        fy_sf_i = (
                            int(np.asarray(sf_fy_arr).tolist()[idx])
                            if idx < len(np.asarray(sf_fy_arr).tolist())
                            else -1
                        )
                        fy_mil_i = (
                            scs_fy_list_pre[idx]
                            if scs_fy_list_pre is not None
                            and idx < len(scs_fy_list_pre)
                            and scs_fy_list_pre[idx]
                            in SUPPORTED_PASSTHROUGH_STATE_CODES
                            else ""
                        )
                        new_mil_i = (
                            resolved_list[idx].state_code
                            if resolved_list[idx].state_code
                            in SUPPORTED_PASSTHROUGH_STATE_CODES
                            else ""
                        )
                        new_sf_i = (
                            0 if new_mil_i else int(resolved_list[idx].state_fips or 0)
                        )
                        if fy_sf_i != new_sf_i or (
                            fy_sf_i == 0 and fy_mil_i != new_mil_i
                        ):
                            cleared_inherited_fy_rows.add(idx)
                            inherited_chain_rows[idx] = (fy_sf_i, fy_mil_i, True)
                        else:
                            updated_inherited_fy_rows.add(idx)
                            inherited_chain_rows[idx] = (fy_sf_i, fy_mil_i, False)
                    active_rows.discard(idx)
                elif is_bg_input and bg_fy_arr is not None and not cur_fy_bgs[idx]:
                    # Blank "" slot in a mixed block_geoid column: check explicit
                    # future legacy state/county move before inheriting carry!
                    if _row_has_conflicting_future_move(idx):
                        active_rows.discard(idx)
                        stopped_cf_rows.add(idx)
                        stopped_here.add(idx)
                        mixed_newly_barred.add(idx)
                    else:
                        carry_rows.add(idx)
                        inferred_slots.setdefault(fy, set()).add(idx)
                # Otherwise fy has only a calculated cache (not an input): keep carrying!

            if mixed_newly_barred:
                barrier_slots.setdefault(fy, set()).update(mixed_newly_barred)
                simulation._geo_barrier_slots = barrier_slots

            if cleared_inherited_fy_rows or updated_inherited_fy_rows:
                simulation._inherited_outlying_substate_slots = inherited_outlying_slots
                for clear_var, attr_name in (
                    ("county_fips", "county_fips"),
                    ("zip_code", "preserved_zip_code"),
                    ("three_digit_zip_code", "preserved_zip3_code"),
                ):
                    if clear_var not in simulation.tax_benefit_system.variables:
                        continue
                    cv_arr = _explicit_input_array(clear_var, fy_period)
                    needs_write_upd = any(
                        bool(getattr(resolved_list[u_idx], attr_name, ""))
                        for u_idx in updated_inherited_fy_rows
                    )
                    if cv_arr is None and not needs_write_upd:
                        continue
                    cv_vals = (
                        [_clean_geo_str(v) for v in np.asarray(cv_arr).tolist()[:n_hh]]
                        if cv_arr is not None
                        else [""] * n_hh
                    )
                    while len(cv_vals) < n_hh:
                        cv_vals.append("")
                    for c_idx in cleared_inherited_fy_rows:
                        cv_vals[c_idx] = ""
                    for u_idx in updated_inherited_fy_rows:
                        cv_vals[u_idx] = str(
                            getattr(resolved_list[u_idx], attr_name, "") or ""
                        )
                    super_set_input(clear_var, fy, np.array(cv_vals, dtype=str))

            if not carry_rows:
                stopped_for_coarse = stopped_here | stopped_explicit_fine_rows
                if stopped_for_coarse and (
                    fy in coarse_slots_post or coarse_slots_post.get(y_str)
                ):
                    fy_coarse_s = (
                        set(coarse_slots_post[fy])
                        if fy in coarse_slots_post
                        else _orig_coarse_at(fy)
                    )
                    for idx in stopped_explicit_fine_rows:
                        if idx not in orig_coarse_slots.get(fy, ()):
                            fy_coarse_s.discard(idx)
                    coarse_slots_post[fy] = fy_coarse_s
                    simulation._coarse_geo_slots = coarse_slots_post
                # If a legacy extended or multi-year dataset stored blank
                # county_fips cells alongside matching state_fips and no
                # block_geoid in this future year, clear an all-blank placeholder
                # column or patch blank/previously-inferred cells in a mixed
                # column (e.g. ["", "06037"]) so county_fips agrees with the
                # carried block without clobbering explicit cells on other rows.
                # Conversely, if any unstopped row moved to a different state or
                # explicit different county at fy (with no block_geoid column),
                # write an empty-block barrier "" at fy so Core does not carry
                # the edited earlier block (and its place_fips/in_nyc) past the
                # move into later years!
                if not is_bg_input:
                    for i in range(n_hh):
                        if i in stopped_cf_rows:
                            continue
                        if _row_has_conflicting_future_move(i):
                            stopped_cf_rows.add(i)
                            stopped_here.add(i)
                    if stopped_here:
                        barrier_bgs = [
                            "" if i in stopped_cf_rows else resolved_list[i].block_geoid
                            for i in range(n_hh)
                        ]
                        super_set_input(
                            "block_geoid", fy, np.array(barrier_bgs, dtype=str)
                        )
                        barrier_slots.setdefault(fy, set()).update(stopped_cf_rows)
                        for i in range(n_hh):
                            if i not in stopped_cf_rows and barrier_bgs[i]:
                                inferred_slots.setdefault(fy, set()).add(i)
                        simulation._geo_barrier_slots = barrier_slots

                    if (
                        not any_territory
                        and cf_fy_h is not None
                        and cf_fy_list is not None
                    ):
                        if (
                            not stopped_cf_rows
                            and all(not c for c in cf_fy_list)
                            and all(_sf_matches_row(i) for i in range(n_hh))
                        ):
                            delete_input_values(cf_fy_h, fy_period, branch_name=branch)
                        else:
                            patched_cf = list(cf_fy_list)
                            any_patched = False
                            for i in range(min(n_hh, len(patched_cf))):
                                if (
                                    i not in stopped_cf_rows
                                    and (not patched_cf[i] or i in fy_inf_cf)
                                    and _sf_matches_row(i)
                                    and resolved_list[i].county_fips
                                    and not resolved_list[i].is_outlying_territory
                                ):
                                    patched_cf[i] = resolved_list[i].county_fips
                                    fy_inf_cf.add(i)
                                    any_patched = True
                            if any_patched:
                                inferred_cf_slots[fy] = fy_inf_cf
                                simulation._inferred_cf_slots = inferred_cf_slots
                                super_set_input(
                                    "county_fips", fy, np.array(patched_cf, dtype=str)
                                )
                continue
            for idx in carry_rows:
                cur_fy_bgs[idx] = resolved_list[idx].block_geoid
            super_set_input("block_geoid", fy, np.array(cur_fy_bgs, dtype=str))
            if fy in coarse_slots_post or stopped_here or stopped_explicit_fine_rows:
                fy_coarse_c = (
                    set(coarse_slots_post[fy])
                    if fy in coarse_slots_post
                    else _orig_coarse_at(fy)
                )
                for idx in stopped_explicit_fine_rows:
                    if idx not in orig_coarse_slots.get(fy, ()):
                        fy_coarse_c.discard(idx)
                y_coarse = coarse_slots_post.get(y_str, set())
                for idx in carry_rows:
                    if idx in y_coarse:
                        fy_coarse_c.add(idx)
                    else:
                        fy_coarse_c.discard(idx)
                coarse_slots_post[fy] = fy_coarse_c
                simulation._coarse_geo_slots = coarse_slots_post
            carry_mask = np.array([i in carry_rows for i in range(n_hh)], dtype=bool)
            fy_preserved_zips = [
                resolved_list[i].preserved_zip_code if i in carry_rows else ""
                for i in range(n_hh)
            ]
            fy_preserved_zip3s = [
                resolved_list[i].preserved_zip3_code if i in carry_rows else ""
                for i in range(n_hh)
            ]
            any_fy_preserved_zip = any(fy_preserved_zips)
            any_fy_preserved_zip3 = any(fy_preserved_zip3s)
            any_fy_territory = any(
                resolved_list[i].is_outlying_territory for i in carry_rows
            )
            any_fy_military = any(
                resolved_list[i].state_code in SUPPORTED_PASSTHROUGH_STATE_CODES
                for i in carry_rows
            )
            any_fy_territory_county = any(
                resolved_list[i].is_outlying_territory
                and bool(resolved_list[i].county_fips)
                for i in carry_rows
            )
            existing_fy_sf = (
                np.asarray(sf_fy_arr, dtype=np.int32).tolist()[:n_hh]
                if sf_fy_arr is not None
                else None
            )
            fy_sf = np.array(
                [
                    (
                        resolved_list[i].state_fips
                        if resolved_list[i].state_fips is not None
                        else 6
                    )
                    if i in carry_rows
                    else (
                        int(cur_fy_bgs[i][:2])
                        if len(cur_fy_bgs[i]) == 15
                        and cur_fy_bgs[i][:2].isascii()
                        and cur_fy_bgs[i][:2].isdigit()
                        else (existing_fy_sf[i] if existing_fy_sf is not None else 6)
                    )
                    for i in range(n_hh)
                ],
                dtype=np.int32,
            )
            cf_fy_arr = _explicit_input_array("county_fips", fy_period)
            existing_fy_cf = (
                [_clean_geo_str(v) for v in np.asarray(cf_fy_arr).tolist()[:n_hh]]
                if cf_fy_arr is not None
                else None
            )
            fy_cf = np.array(
                [
                    resolved_list[i].county_fips
                    if i in carry_rows
                    else (
                        cur_fy_bgs[i][:5]
                        if len(cur_fy_bgs[i]) == 15
                        and cur_fy_bgs[i][:5].isascii()
                        and cur_fy_bgs[i][:5].isdigit()
                        else (existing_fy_cf[i] if existing_fy_cf is not None else "")
                    )
                    for i in range(n_hh)
                ],
                dtype=str,
            )
            scs_fy_arr = _explicit_input_array("state_code_str", fy_period)
            existing_fy_scs = (
                [_clean_geo_str(v) for v in np.asarray(scs_fy_arr).tolist()[:n_hh]]
                if scs_fy_arr is not None
                else None
            )
            fy_scs = np.array(
                [
                    resolved_list[i].state_code
                    if i in carry_rows
                    else (
                        STATE_FIPS_TO_CODE.get(int(cur_fy_bgs[i][:2]), "")
                        if len(cur_fy_bgs[i]) == 15
                        and cur_fy_bgs[i][:2].isascii()
                        and cur_fy_bgs[i][:2].isdigit()
                        else (
                            existing_fy_scs[i]
                            if existing_fy_scs is not None
                            else STATE_FIPS_TO_CODE.get(int(fy_sf[i]), "")
                        )
                    )
                    for i in range(n_hh)
                ],
                dtype=str,
            )
            if any_fy_territory:
                super_set_input("state_fips", fy, fy_sf)
                if any_fy_military:
                    super_set_input("state_code_str", fy, fy_scs)
                if any_fy_territory_county:
                    super_set_input("county_fips", fy, fy_cf)
            if not any_fy_territory and carry_mask.all():
                fy_shadow_vars: list[str] = []
                for dv in derived_vars:
                    if dv == "zip_code" and any_fy_preserved_zip:
                        continue
                    dv_holder = simulation.get_holder(dv)
                    delete_input_values(dv_holder, fy_period, branch_name=branch)
                    if ancestor_branches and any(
                        dv_holder._get_array_from_storage(fy_period, ab) is not None
                        for ab in ancestor_branches
                    ):
                        fy_shadow_vars.append(dv)
                if any_fy_preserved_zip:
                    zctas_fy = lookup_blocks(
                        np.array(cur_fy_bgs, dtype=str)
                    ).zcta.tolist()
                    super_set_input(
                        "zip_code",
                        fy,
                        np.array(
                            [
                                fy_preserved_zips[i] or str(zctas_fy[i] or "")
                                for i in range(n_hh)
                            ],
                            dtype=str,
                        ),
                    )
                if fy_shadow_vars:
                    _patch_us_derived_columns_for_rows(
                        simulation,
                        fy_period,
                        cur_fy_bgs,
                        carry_mask,
                        derived_vars=fy_shadow_vars,
                        fips_to_county_idx=fips_to_county_idx,
                        super_set_input=super_set_input,
                        explicit_sf=fy_sf,
                        explicit_cf=fy_cf,
                        explicit_state_codes=fy_scs.tolist(),
                        preserved_zips=(
                            fy_preserved_zips if any_fy_preserved_zip else None
                        ),
                        preserved_zip3s=(
                            fy_preserved_zip3s if any_fy_preserved_zip3 else None
                        ),
                    )
            else:
                _patch_us_derived_columns_for_rows(
                    simulation,
                    fy_period,
                    cur_fy_bgs,
                    carry_mask,
                    derived_vars=derived_vars,
                    fips_to_county_idx=fips_to_county_idx,
                    super_set_input=super_set_input,
                    explicit_sf=fy_sf,
                    explicit_cf=fy_cf,
                    explicit_state_codes=fy_scs.tolist(),
                    preserved_zips=fy_preserved_zips if any_fy_preserved_zip else None,
                    preserved_zip3s=(
                        fy_preserved_zip3s if any_fy_preserved_zip3 else None
                    ),
                    input_keys=input_keys_now,
                    visible_branches=visible_branches,
                )
                if (
                    any_fy_preserved_zip
                    and _explicit_input_array("zip_code", fy_period) is None
                ):
                    zctas_fy = lookup_blocks(
                        np.array(cur_fy_bgs, dtype=str)
                    ).zcta.tolist()
                    super_set_input(
                        "zip_code",
                        fy,
                        np.array(
                            [
                                fy_preserved_zips[i] or str(zctas_fy[i] or "")
                                for i in range(n_hh)
                            ],
                            dtype=str,
                        ),
                    )
                if (
                    any_fy_preserved_zip3
                    and not any_fy_preserved_zip
                    and _explicit_input_array("three_digit_zip_code", fy_period) is None
                ):
                    zctas_fy = lookup_blocks(
                        np.array(cur_fy_bgs, dtype=str)
                    ).zcta.tolist()
                    super_set_input(
                        "three_digit_zip_code",
                        fy,
                        np.array(
                            [
                                fy_preserved_zip3s[i]
                                or (
                                    str(zctas_fy[i])[:3]
                                    if len(str(zctas_fy[i] or "")) >= 3
                                    else ""
                                )
                                for i in range(n_hh)
                            ],
                            dtype=str,
                        ),
                    )

        # Invalidate all non-input calculated caches at or after the edited period
        # on THIS branch so warmed taxes/benefits recompute under the new geography.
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
                    if kb != branch:
                        continue
                    if not eternal and kp.start < p_obj.start:
                        continue
                    if var_name in keep and kp.start == p_obj.start:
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
        if not preserve_county_fips and prepared.get("variable_name") in (
            "county_fips",
            "county",
            "county_str",
            "block_geoid",
            "tract_geoid",
        ):
            provider = _ensure_private_spm_provider(simulation, copy_receipts=True)
            record = getattr(provider, "record_county_input_types", None)
            if record is not None and y_str.isdigit():
                year_int = int(y_str)
                if len(edited_indices) >= n_hh:
                    record(year_int, ())
                else:
                    untyped = getattr(provider, "_untyped_counties", None)
                    if isinstance(untyped, dict):
                        untouched_cfs = {
                            resolved_list[i].county_fips
                            for i in range(n_hh)
                            if i not in edited_indices and resolved_list[i].county_fips
                        }
                        for k in list(untyped.keys()):
                            if k[0] != year_int:
                                continue
                            norm_k = _clean_county_fips_cell(k[1])
                            if norm_k not in untouched_cfs:
                                del untyped[k]
                    untouched_cf_vals = tuple(
                        (prepared.get("untouched_non_text_cf") or {}).values()
                    )
                    if untouched_cf_vals:
                        record(year_int, untouched_cf_vals)
        if hasattr(simulation, "_record_own_county_input_types"):
            simulation._record_own_county_input_types(y_str)
        if (
            preserved_non_text_for_spm or preserved_untyped_entries
        ) and y_str.isdigit():
            provider = _ensure_private_spm_provider(simulation, copy_receipts=True)
            if preserved_non_text_for_spm:
                record = getattr(provider, "record_county_input_types", None)
                if record is not None:
                    record(int(y_str), tuple(preserved_non_text_for_spm))
            if preserved_untyped_entries:
                untyped_post = getattr(provider, "_untyped_counties", None)
                if isinstance(untyped_post, dict):
                    untyped_post.update(preserved_untyped_entries)
    finally:
        simulation._syncing_geo_input = False


def _ensure_private_spm_provider(sim, *, copy_receipts: bool = True):
    """Ensure ``sim`` owns an isolated ``spm_forecast_provider`` before mutating receipts.

    Using ``id(sim)`` as the ownership token guarantees a branched child created via
    ``parent.get_branch(...)`` (which shallow-copies parent attributes) never mutates
    its parent's SPM receipt state.
    """
    provider = getattr(sim.tax_benefit_system, "spm_forecast_provider", None)
    if provider is None:
        return None
    if getattr(sim, "_spm_provider_owner_id", None) != id(sim) and hasattr(
        provider, "snapshot"
    ):
        from copy import copy as shallow_copy

        isolated_tbs = shallow_copy(sim.tax_benefit_system)
        isolated_tbs.spm_forecast_provider = provider.snapshot(
            copy_receipts=copy_receipts
        )
        isolated_tbs.simulation = sim
        sim.tax_benefit_system = isolated_tbs
        sim._spm_provider_owner_id = id(sim)
        return isolated_tbs.spm_forecast_provider
    return provider


def _prevalidate_flat_us_geography(
    normalized_input: Mapping[str, Any],
    *,
    blank_flat_slots: set[tuple[str, str, int]],
    default_year: str | None,
) -> None:
    """Validate combined per-(year, row) flat geography constraints before mutating a simulation."""
    by_year_row: dict[tuple[str, int], dict[str, Any]] = {}
    for key, raw_val in normalized_input.items():
        if key not in GEOGRAPHY_CONSTRAINT_VARIABLES or raw_val is None:
            continue
        if isinstance(raw_val, Mapping):
            items = [
                (_period_to_year_str(p_k) or str(p_k), p_v)
                for p_k, p_v in raw_val.items()
            ]
        else:
            items = [(default_year or "__scalar__", raw_val)]
        for y_str, p_val in items:
            if p_val is None:
                continue
            vals = (
                list(p_val) if isinstance(p_val, (list, tuple, np.ndarray)) else [p_val]
            )
            for idx, v in enumerate(vals):
                if (key, y_str, idx) in blank_flat_slots:
                    continue
                if v is None or (isinstance(v, str) and not v.strip()):
                    continue
                row = by_year_row.setdefault((y_str, idx), {})
                if key in row and _canonical_single_us_constraint(
                    key, row[key]
                ) != _canonical_single_us_constraint(key, v):
                    raise GeographyConflictError(
                        f"Conflicting {key} values within year {y_str}: "
                        f"{row[key]!r} vs {v!r}."
                    )
                row[key] = v
    for row in by_year_row.values():
        if row:
            resolve_block_geoid(row)


def _clean_county_fips_cell(v: Any) -> str:
    """Return a trimmed county_fips string or '' for missing/sentinel values.

    Normalizes unpadded 4-digit full county FIPS (states 01-09, e.g. 4013 -> '04013').
    """
    if v is None:
        return ""
    if isinstance(v, (float, np.floating)):
        if np.isnan(v):
            return ""
        if float(v).is_integer():
            v = int(v)
    try:
        import pandas as pd

        if pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    s = (v.decode("utf-8") if isinstance(v, bytes) else str(v)).strip()
    if "." in s:
        lead_f, _, frac_f = s.partition(".")
        if lead_f.isascii() and lead_f.isdigit() and frac_f and set(frac_f) == {"0"}:
            s = lead_f
    if not s or s.lower() in ("0", "000", "00000", "nan", "none", "<na>"):
        return ""
    if len(s) == 4 and s.isascii() and s.isdigit() and s[0] != "0":
        return f"0{s}"
    return s


def carry_preserved_zip_codes(
    simulation,
    period,
    block_geoids: np.ndarray,
    zcta: np.ndarray,
) -> np.ndarray:
    """Carry forward explicit non-ZCTA postal ``zip_code`` overrides across periods
    while the household's ``block_geoid`` (or outlying territory) carries unchanged.
    """
    if simulation is None or "zip_code" not in simulation.tax_benefit_system.variables:
        return zcta
    zc_holder = simulation.get_holder("zip_code")
    prior_zc_periods = sorted(
        (kp for kp in zc_holder.get_known_periods() if kp.start < period.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    if not prior_zc_periods:
        return zcta

    from policyengine_core import periods as pe_periods
    from policyengine_us.tools.period_branch import _input_keys

    input_keys = _input_keys(simulation)
    visible_branches = list(simulation._get_visible_branch_names())
    zc_is_input = getattr(zc_holder, "_is_input", None)

    explicit_zc_by_period: list[tuple[Any, list[Any]]] = []
    for kp in prior_zc_periods:
        zc_arr = None
        for vb in visible_branches:
            cand = zc_holder._get_array_from_storage(kp, vb)
            if cand is None:
                continue
            if ("zip_code", vb, kp) in input_keys and (
                zc_is_input is None or zc_is_input(kp, vb)
            ):
                zc_arr = cand
            break
        if zc_arr is not None:
            explicit_zc_by_period.append((kp, np.asarray(zc_arr).tolist()))
    if not explicit_zc_by_period:
        return zcta

    n_hh = len(zcta)
    bg_strs = [_clean_geo_str(v) for v in np.asarray(block_geoids).tolist()[:n_hh]]
    zcta_strs = [_clean_geo_str(v) for v in np.asarray(zcta).tolist()[:n_hh]]

    # Find each row's latest non-inferred explicit block/territory/move source period <= period.
    inferred_slots = getattr(simulation, "_inferred_geo_slots", None) or {}
    barrier_slots = getattr(simulation, "_geo_barrier_slots", None) or {}
    explicit_move_slots = getattr(simulation, "_explicit_move_slots", None) or {}
    source_start: list[Any] = [None] * n_hh

    def _bump_source(row_i: int, start_date: Any) -> None:
        if 0 <= row_i < n_hh and (
            source_start[row_i] is None or start_date > source_start[row_i]
        ):
            source_start[row_i] = start_date

    if "block_geoid" in simulation.tax_benefit_system.variables:
        bg_h = simulation.get_holder("block_geoid")
        bg_is_inp = getattr(bg_h, "_is_input", None)
        for kp in bg_h.get_known_periods():
            if kp.start > period.start:
                continue
            kp_y = _period_to_year_str(kp)
            kp_inf = inferred_slots.get(kp_y, set()) if kp_y else set()
            arr = None
            for vb in visible_branches:
                cand = bg_h._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("block_geoid", vb, kp) in input_keys and (
                    bg_is_inp is None or bg_is_inp(kp, vb)
                ):
                    arr = cand
                break
            if arr is None:
                continue
            for idx, raw_b in enumerate(np.asarray(arr).tolist()[:n_hh]):
                if idx not in kp_inf and _clean_geo_str(raw_b):
                    _bump_source(idx, kp.start)

    if "state_fips" in simulation.tax_benefit_system.variables:
        sf_h = simulation.get_holder("state_fips")
        sf_is_inp = getattr(sf_h, "_is_input", None)
        for kp in sf_h.get_known_periods():
            if kp.start > period.start:
                continue
            kp_y = _period_to_year_str(kp)
            kp_inf = inferred_slots.get(kp_y, set()) if kp_y else set()
            arr = None
            for vb in visible_branches:
                cand = sf_h._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("state_fips", vb, kp) in input_keys and (
                    sf_is_inp is None or sf_is_inp(kp, vb)
                ):
                    arr = cand
                break
            if arr is None:
                continue
            for idx, raw_sf in enumerate(np.asarray(arr).tolist()[:n_hh]):
                if idx in kp_inf:
                    continue
                try:
                    sf_int = int(raw_sf)
                    if sf_int in OUTLYING_TERRITORY_STATE_FIPS or sf_int == 0:
                        _bump_source(idx, kp.start)
                except (TypeError, ValueError):
                    pass

    for slot_map in (barrier_slots, explicit_move_slots):
        for y_s, idxs in slot_map.items():
            try:
                p_s = pe_periods.period(y_s)
            except Exception:
                continue
            if p_s.start <= period.start:
                for idx in idxs:
                    _bump_source(idx, p_s.start)

    from microcosm.geo.countries.us import (
        _military_state_for_zip,
        _territory_state_for_zip,
        _unpopulated_zcta_jurisdictions,
    )

    unpop_map = _unpopulated_zcta_jurisdictions(_us_resolver()._spine_path)
    out = list(zcta_strs)
    done = [False] * n_hh
    changed = False
    for kp, zc_vals in explicit_zc_by_period:
        for idx, raw_z in enumerate(zc_vals[:n_hh]):
            if done[idx]:
                continue
            if source_start[idx] is not None and kp.start < source_start[idx]:
                done[idx] = True
                continue
            z_s = _clean_geo_str(raw_z)
            if not (z_s and z_s.isascii() and z_s.isdigit() and 1 <= int(z_s) <= 99950):
                continue
            z_pad = z_s.zfill(5)
            done[idx] = True
            cur_bg = bg_strs[idx]
            cur_zcta = zcta_strs[idx]
            if cur_bg:
                bg_cf_int = (
                    int(cur_bg[:5]) if len(cur_bg) >= 5 and cur_bg[:5].isdigit() else 0
                )
                unpop_cfs = unpop_map.get(int(z_pad), ((), ()))[0]
                if z_pad != cur_zcta and (
                    not cur_zcta
                    or z_pad[:3] == cur_zcta[:3]
                    or (bg_cf_int > 0 and bg_cf_int in unpop_cfs)
                ):
                    out[idx] = z_pad
                    changed = True
            elif (
                _territory_state_for_zip(int(z_pad))
                in SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS
                or _military_state_for_zip(int(z_pad))
                in SUPPORTED_PASSTHROUGH_STATE_CODES
            ):
                out[idx] = z_pad
                changed = True
        if all(done):
            break

    return np.array(out, dtype=str) if changed else zcta


def carry_preserved_zip3_codes(
    simulation,
    period,
    zip3: np.ndarray,
    block_geoids: np.ndarray,
) -> np.ndarray:
    """Preserve explicit territory/military ``three_digit_zip_code`` across later years."""
    if (
        simulation is None
        or "three_digit_zip_code" not in simulation.tax_benefit_system.variables
    ):
        return zip3

    z3_holder = simulation.get_holder("three_digit_zip_code")
    prior_z3_periods = sorted(
        (kp for kp in z3_holder.get_known_periods() if kp.start < period.start),
        key=lambda kp: kp.start,
        reverse=True,
    )
    if not prior_z3_periods:
        return zip3

    from policyengine_core import periods as pe_periods
    from policyengine_us.tools.period_branch import _input_keys

    input_keys = _input_keys(simulation)
    visible_branches = list(simulation._get_visible_branch_names())
    z3_is_input = getattr(z3_holder, "_is_input", None)

    explicit_z3_by_period: list[tuple[Any, list[Any]]] = []
    for kp in prior_z3_periods:
        z3_arr = None
        for vb in visible_branches:
            cand = z3_holder._get_array_from_storage(kp, vb)
            if cand is None:
                continue
            if ("three_digit_zip_code", vb, kp) in input_keys and (
                z3_is_input is None or z3_is_input(kp, vb)
            ):
                z3_arr = cand
            break
        if z3_arr is not None:
            explicit_z3_by_period.append((kp, np.asarray(z3_arr).tolist()))
    if not explicit_z3_by_period:
        return zip3

    n_hh = len(zip3)
    bg_strs = [_clean_geo_str(v) for v in np.asarray(block_geoids).tolist()[:n_hh]]
    z3_strs = [_clean_geo_str(v) for v in np.asarray(zip3).tolist()[:n_hh]]

    inferred_slots = getattr(simulation, "_inferred_geo_slots", None) or {}
    barrier_slots = getattr(simulation, "_geo_barrier_slots", None) or {}
    explicit_move_slots = getattr(simulation, "_explicit_move_slots", None) or {}
    source_start: list[Any] = [None] * n_hh

    def _bump_source(row_i: int, start_date: Any) -> None:
        if 0 <= row_i < n_hh and (
            source_start[row_i] is None or start_date > source_start[row_i]
        ):
            source_start[row_i] = start_date

    if "block_geoid" in simulation.tax_benefit_system.variables:
        bg_h = simulation.get_holder("block_geoid")
        bg_is_inp = getattr(bg_h, "_is_input", None)
        for kp in bg_h.get_known_periods():
            if kp.start > period.start:
                continue
            kp_y = _period_to_year_str(kp)
            kp_inf = inferred_slots.get(kp_y, set()) if kp_y else set()
            arr = None
            for vb in visible_branches:
                cand = bg_h._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("block_geoid", vb, kp) in input_keys and (
                    bg_is_inp is None or bg_is_inp(kp, vb)
                ):
                    arr = cand
                break
            if arr is None:
                continue
            for idx, raw_b in enumerate(np.asarray(arr).tolist()[:n_hh]):
                if idx not in kp_inf and _clean_geo_str(raw_b):
                    _bump_source(idx, kp.start)

    if "state_fips" in simulation.tax_benefit_system.variables:
        sf_h = simulation.get_holder("state_fips")
        sf_is_inp = getattr(sf_h, "_is_input", None)
        for kp in sf_h.get_known_periods():
            if kp.start > period.start:
                continue
            kp_y = _period_to_year_str(kp)
            kp_inf = inferred_slots.get(kp_y, set()) if kp_y else set()
            arr = None
            for vb in visible_branches:
                cand = sf_h._get_array_from_storage(kp, vb)
                if cand is None:
                    continue
                if ("state_fips", vb, kp) in input_keys and (
                    sf_is_inp is None or sf_is_inp(kp, vb)
                ):
                    arr = cand
                break
            if arr is None:
                continue
            for idx, raw_sf in enumerate(np.asarray(arr).tolist()[:n_hh]):
                if idx in kp_inf:
                    continue
                try:
                    sf_int = int(raw_sf)
                    if sf_int in OUTLYING_TERRITORY_STATE_FIPS or sf_int == 0:
                        _bump_source(idx, kp.start)
                except (TypeError, ValueError):
                    pass

    for slot_map in (barrier_slots, explicit_move_slots):
        for y_s, idxs in slot_map.items():
            try:
                p_s = pe_periods.period(y_s)
            except Exception:
                continue
            if p_s.start <= period.start:
                for idx in idxs:
                    _bump_source(idx, p_s.start)

    from microcosm.geo.countries.us import (
        MILITARY_POSTAL_ZIP3,
        OUTLYING_TERRITORY_ZIP3,
    )

    supported_z3s = {
        z3_i
        for sf in SUPPORTED_OUTLYING_TERRITORY_STATE_FIPS
        for z3_i in OUTLYING_TERRITORY_ZIP3.get(sf, ())
    } | {
        z3_i
        for mc in SUPPORTED_PASSTHROUGH_STATE_CODES
        for z3_i in MILITARY_POSTAL_ZIP3.get(mc, ())
    }

    out = list(z3_strs)
    done = [bool(z3_strs[i]) or bool(bg_strs[i]) for i in range(n_hh)]
    changed = False
    for kp, z3_vals in explicit_z3_by_period:
        for idx, raw_z3 in enumerate(z3_vals[:n_hh]):
            if done[idx]:
                continue
            if source_start[idx] is not None and kp.start < source_start[idx]:
                done[idx] = True
                continue
            z3_s = _clean_geo_str(raw_z3)
            if not (
                z3_s and z3_s.isascii() and z3_s.isdigit() and 1 <= int(z3_s) <= 999
            ):
                continue
            z3_pad = z3_s.zfill(3)
            done[idx] = True
            if int(z3_pad) in supported_z3s:
                out[idx] = z3_pad
                changed = True
        if all(done):
            break

    return np.array(out, dtype=str) if changed else zip3


def _is_populated_us_simulation(simulation) -> bool:
    """Return True if ``simulation`` already holds any inputs or cached values."""
    if simulation is None or not getattr(simulation, "populations", None):
        return False
    if getattr(simulation, "_user_input_keys", None) or getattr(
        simulation, "_fast_cache", None
    ):
        return True
    for pop in simulation.populations.values():
        for holder in pop._holders.values():
            if holder.get_known_periods():
                return True
    return False


def _commit_staged_us_simulation(target, staging) -> None:
    """Atomically swap a successfully rebuilt staging simulation's state onto target."""
    target.build_from_populations(staging.populations)
    for pop in target.populations.values():
        for holder in pop._holders.values():
            holder.simulation = target
    target.branches = {}
    target._fast_cache = dict(getattr(staging, "_fast_cache", {}) or {})
    target.invalidated_caches = set()
    if hasattr(target, "_user_input_keys"):
        target._user_input_keys = set(getattr(staging, "_user_input_keys", set()))
    if hasattr(target, "_store_history") and hasattr(staging, "_store_history"):
        target._store_history = staging._store_history
    target._inferred_geo_slots = getattr(staging, "_inferred_geo_slots", {})
    target._coarse_geo_slots = getattr(staging, "_coarse_geo_slots", {})
    target._coarse_geo_constraints = getattr(staging, "_coarse_geo_constraints", {})
    target._geo_barrier_slots = getattr(staging, "_geo_barrier_slots", {})
    target._explicit_move_slots = getattr(staging, "_explicit_move_slots", {})
    target._dataset_year_geo_constraints = getattr(
        staging, "_dataset_year_geo_constraints", {}
    )
    target._inferred_cf_slots = getattr(staging, "_inferred_cf_slots", {})
    target._inherited_outlying_substate_slots = getattr(
        staging, "_inherited_outlying_substate_slots", {}
    )
    if getattr(staging, "_spm_provider_owner_id", None) == id(staging):
        target.tax_benefit_system = staging.tax_benefit_system
        target._spm_provider_owner_id = id(target)
    elif getattr(target, "_spm_provider_owner_id", None) == id(target):
        provider = getattr(target.tax_benefit_system, "spm_forecast_provider", None)
        if provider is not None and hasattr(provider, "_county_input_types"):
            provider._county_input_types = {}
    if getattr(target, "tax_benefit_system", None) is not None:
        target.tax_benefit_system.simulation = target
    target._us_geo_post_init_ready = getattr(staging, "_us_geo_post_init_ready", True)
    if (
        getattr(target, "baseline", None) is not None
        and getattr(target, "reform", None) is not None
    ):
        baseline_tbs = target.baseline.tax_benefit_system
        target.baseline = target.get_branch("baseline")
        target.baseline.trace = target.trace
        target.baseline.tracer = target.tracer
        target.baseline.tax_benefit_system = baseline_tbs
        if hasattr(target.baseline, "_bind_to_tax_benefit_system"):
            target.baseline._bind_to_tax_benefit_system()
        if hasattr(target, "input_variables"):
            target.baseline.input_variables = list(target.input_variables)


_GEOGRAPHY_SYNC_INSTALLED = False


def _normalize_flat_state_value(
    key: str,
    raw_val: Any,
    *,
    blank_slots_out: set[tuple[str, str, int]] | None = None,
    default_year: str | None = None,
) -> Any:
    """Validate and canonicalize flat state_code/state_name aliases (e.g. 'California' -> 'CA'),
    recording blank '' cells in ``blank_slots_out`` so carry-forward preserves prior years.
    """

    def _norm_one(v: Any, y_str: str | None, idx: int) -> Any:
        if v is None:
            return None
        if isinstance(v, str) and not v.strip():
            if blank_slots_out is not None and y_str is not None:
                blank_slots_out.add((key, y_str, idx))
            return "CA"
        res = resolve_block_geoid({key: v})
        if key in ("state_code", "state_name") and res.state_fips in STATE_FIPS_TO_CODE:
            return STATE_FIPS_TO_CODE[res.state_fips]
        return v

    if isinstance(raw_val, Mapping):
        out = {}
        for p_k, p_val in raw_val.items():
            y_str = _period_to_year_str(p_k)
            if isinstance(p_val, (list, tuple, np.ndarray)):
                out[p_k] = [_norm_one(v, y_str, i) for i, v in enumerate(p_val)]
            else:
                out[p_k] = _norm_one(p_val, y_str, 0)
        return out
    if isinstance(raw_val, (list, tuple, np.ndarray)):
        return [_norm_one(v, default_year, i) for i, v in enumerate(raw_val)]
    return _norm_one(raw_val, default_year, 0)


def install_geography_spine_sync() -> None:
    """Hook ``SimulationBuilder`` for flat YAML situations and entity axes."""
    global _GEOGRAPHY_SYNC_INSTALLED
    if _GEOGRAPHY_SYNC_INSTALLED:
        return
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    original_build_from_variables = SimulationBuilder.build_from_variables
    original_build_from_entities = SimulationBuilder.build_from_entities

    # ``wraps`` carries the wrapped builders' marker attributes onto these
    # wrappers. The LTCI installer in system.py runs again at runtime and
    # re-wraps a builder that lacks its marker, which would put a second
    # LTCI layer outside the geography step.
    @wraps(original_build_from_variables)
    def wrapped_build_from_variables(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        call_input = input_dict
        blank_flat_slots: set[tuple[str, str, int]] = set()
        if getattr(tax_benefit_system, "_us_geography_spine", False) and isinstance(
            input_dict, Mapping
        ):
            # Pre-validate supplied geography values and canonicalize state
            # aliases (e.g. "California" / "ca" -> "CA") before Core's
            # Enum.encode so valid aliases succeed and unsupported values
            # (e.g. "AS" or "¹0001") raise GeographyConflictError.
            default_year = _period_to_year_str(self.default_period)
            normalized_input = dict(input_dict)
            for key, raw_val in input_dict.items():
                if key not in GEOGRAPHY_CONSTRAINT_VARIABLES:
                    continue
                if key in ("state_code", "state_name"):
                    normalized_input[key] = _normalize_flat_state_value(
                        key,
                        raw_val,
                        blank_slots_out=blank_flat_slots,
                        default_year=default_year,
                    )
                    continue
                var_obj = tax_benefit_system.variables.get(key)
                var_vtype = getattr(var_obj, "value_type", str)
                blank_scalar = (
                    False if var_vtype is bool else (0 if var_vtype is int else "")
                )
                if isinstance(raw_val, Mapping):
                    new_map = {}
                    changed_map = False
                    for p_k, p_val in raw_val.items():
                        y_str = _period_to_year_str(p_k)
                        if p_val is None:
                            changed_map = True
                            continue
                        vals = (
                            list(p_val)
                            if isinstance(p_val, (list, tuple, np.ndarray))
                            else [p_val]
                        )
                        for i_v, v in enumerate(vals):
                            if v is None:
                                if y_str is not None:
                                    blank_flat_slots.add((key, y_str, i_v))
                            elif key in (
                                "three_digit_zip_code",
                                "zip_code",
                                "place_fips",
                                "county_fips",
                                "puma",
                                "sldu",
                                "sldl",
                            ) or (
                                key == "state_fips"
                                and isinstance(v, (int, np.integer))
                                and not isinstance(v, bool)
                                and int(v) == 0
                            ):
                                # Defer context-dependent keys and state_fips=0 to combined
                                # per-row _prevalidate_flat_us_geography so multi-state ZIPs
                                # (state_code='UT' + zip_code='84048'), short county/place/
                                # district codes, and military exports validate jointly while
                                # standalone invalid values still raise.
                                continue
                            else:
                                resolve_block_geoid({key: v})
                        if (
                            key == "county_fips"
                            and isinstance(p_val, (list, tuple))
                            and any(
                                v is not None and not isinstance(v, (str, bytes))
                                for v in p_val
                            )
                        ):
                            new_map[p_k] = np.array(
                                ["" if v is None else v for v in p_val], dtype=object
                            )
                            changed_map = True
                        elif isinstance(p_val, (list, tuple, np.ndarray)) and any(
                            v is None for v in p_val
                        ):
                            new_map[p_k] = [
                                blank_scalar if v is None else v for v in p_val
                            ]
                            changed_map = True
                        else:
                            new_map[p_k] = p_val
                    if changed_map:
                        if new_map:
                            normalized_input[key] = new_map
                        else:
                            normalized_input.pop(key, None)
                else:
                    if raw_val is None:
                        normalized_input.pop(key, None)
                        continue
                    vals = (
                        list(raw_val)
                        if isinstance(raw_val, (list, tuple, np.ndarray))
                        else [raw_val]
                    )
                    for i_v, v in enumerate(vals):
                        if v is None:
                            if default_year is not None:
                                blank_flat_slots.add((key, default_year, i_v))
                        elif key in (
                            "three_digit_zip_code",
                            "zip_code",
                            "place_fips",
                            "county_fips",
                            "puma",
                            "sldu",
                            "sldl",
                        ) or (
                            key == "state_fips"
                            and isinstance(v, (int, np.integer))
                            and not isinstance(v, bool)
                            and int(v) == 0
                        ):
                            continue
                        else:
                            resolve_block_geoid({key: v})
                    if (
                        key == "county_fips"
                        and isinstance(raw_val, (list, tuple))
                        and any(
                            v is not None and not isinstance(v, (str, bytes))
                            for v in raw_val
                        )
                    ):
                        normalized_input[key] = np.array(
                            ["" if v is None else v for v in raw_val], dtype=object
                        )
                    elif isinstance(raw_val, (list, tuple, np.ndarray)) and any(
                        v is None for v in raw_val
                    ):
                        normalized_input[key] = [
                            blank_scalar if v is None else v for v in raw_val
                        ]
            _prevalidate_flat_us_geography(
                normalized_input,
                blank_flat_slots=blank_flat_slots,
                default_year=default_year,
            )
            call_input = normalized_input
        is_us = getattr(tax_benefit_system, "_us_geography_spine", False)
        use_staging = is_us and _is_populated_us_simulation(simulation)
        if use_staging:
            from policyengine_core.simulations.simulation import refuse_on_read_only

            refuse_on_read_only(simulation, "SimulationBuilder.build_from_variables")
        build_tbs = tax_benefit_system
        target_sim = None if use_staging else simulation
        if (
            is_us
            and target_sim is not None
            and isinstance(call_input, Mapping)
            and "county_fips" in call_input
            and hasattr(
                getattr(tax_benefit_system, "spm_forecast_provider", None), "snapshot"
            )
        ):
            raw_cf = call_input["county_fips"]
            cf_items = (
                list(raw_cf.values()) if isinstance(raw_cf, Mapping) else [raw_cf]
            )
            has_non_text_cf = False
            for item in cf_items:
                seq = (
                    list(item)
                    if isinstance(item, (list, tuple, np.ndarray))
                    else [item]
                )
                if any(v is not None and not isinstance(v, (str, bytes)) for v in seq):
                    has_non_text_cf = True
                    break
            if has_non_text_cf and (
                getattr(target_sim, "tax_benefit_system", None) is tax_benefit_system
            ):
                _ensure_private_spm_provider(target_sim, copy_receipts=False)
                build_tbs = target_sim.tax_benefit_system
        if target_sim is not None:
            target_sim._us_geo_post_init_ready = False
        prev_tbs_sim = getattr(build_tbs, "simulation", None)
        try:
            sim = original_build_from_variables(self, build_tbs, call_input, target_sim)
            if is_us:
                resolve_simulation_geography(
                    sim,
                    default_period=self.default_period,
                    blank_flat_slots=blank_flat_slots or None,
                )
                provider = getattr(tax_benefit_system, "spm_forecast_provider", None)
                if (
                    provider is not None
                    and "county_fips" in tax_benefit_system.variables
                ):
                    cf_holder = sim.get_holder("county_fips")
                    non_text_entries = []
                    for kp in dict.fromkeys(cf_holder.get_known_periods()):
                        cf_arr = cf_holder.get_array(kp, sim.branch_name)
                        if cf_arr is not None and cf_arr.dtype.kind not in "SU":
                            non_text_entries.append((kp, cf_arr))
                    if non_text_entries:
                        target_provider = _ensure_private_spm_provider(
                            sim, copy_receipts=False
                        )
                        record = getattr(
                            target_provider, "record_county_input_types", None
                        )
                        if record is not None:
                            for kp, cf_arr in non_text_entries:
                                record(int(kp.start.year), cf_arr)
                sim._us_geo_post_init_ready = True
                if use_staging:
                    _commit_staged_us_simulation(simulation, sim)
                    return simulation
            return sim
        except Exception:
            if use_staging:
                build_tbs.simulation = prev_tbs_sim
            raise

    @wraps(original_build_from_entities)
    def wrapped_build_from_entities(
        self, tax_benefit_system, input_dict, simulation=None
    ):
        is_us = getattr(tax_benefit_system, "_us_geography_spine", False)
        axis_targets_by_var_year = {}
        axis_targets_any_year = {}
        proto_hh_count = None
        proto_supplied_var_years = {}
        call_input = input_dict
        local_inferred_slots: dict[str, set[int]] | None = None
        local_post_supplied: dict[int, set[tuple[str, str]]] | None = None
        local_coarse_slots: dict[str, set[int]] | None = None
        local_inherited_outlying_slots: dict[str, set[int]] | None = None
        if is_us:
            (
                axis_targets_by_var_year,
                axis_targets_any_year,
                proto_hh_count,
                proto_supplied_var_years,
            ) = _extract_us_axis_context(input_dict, default_period=self.default_period)
            if isinstance(input_dict, Mapping) and not isinstance(
                input_dict, _PreprocessedUSSituation
            ):
                local_inferred_slots = {}
                local_post_supplied = {}
                local_coarse_slots = {}
                local_inherited_outlying_slots = {}
                call_input = resolve_situation_geography(
                    input_dict,
                    default_period=self.default_period,
                    inferred_slots_out=local_inferred_slots,
                    post_supplied_out=local_post_supplied,
                    coarse_slots_out=local_coarse_slots,
                    inherited_outlying_slots_out=local_inherited_outlying_slots,
                )
        use_staging = is_us and _is_populated_us_simulation(simulation)
        if use_staging:
            from policyengine_core.simulations.simulation import refuse_on_read_only

            refuse_on_read_only(simulation, "SimulationBuilder.build_from_entities")
        target_sim = None if use_staging else simulation
        if target_sim is not None:
            target_sim._us_geo_post_init_ready = False
        prev_tbs_sim = getattr(tax_benefit_system, "simulation", None)
        try:
            sim = original_build_from_entities(
                self, tax_benefit_system, call_input, target_sim
            )
            if is_us:
                if local_inferred_slots is not None:
                    n_hh = sim.household.count
                    if (
                        proto_hh_count
                        and proto_hh_count > 0
                        and n_hh > proto_hh_count
                        and n_hh % proto_hh_count == 0
                    ):
                        copies = n_hh // proto_hh_count
                        sim._inferred_geo_slots = {
                            k: {
                                c * proto_hh_count + i for c in range(copies) for i in v
                            }
                            for k, v in local_inferred_slots.items()
                        }
                    else:
                        sim._inferred_geo_slots = {
                            k: set(v) for k, v in local_inferred_slots.items()
                        }
                if local_coarse_slots is not None:
                    n_hh = sim.household.count
                    if (
                        proto_hh_count
                        and proto_hh_count > 0
                        and n_hh > proto_hh_count
                        and n_hh % proto_hh_count == 0
                    ):
                        copies = n_hh // proto_hh_count
                        sim._coarse_geo_slots = {
                            k: {
                                c * proto_hh_count + i for c in range(copies) for i in v
                            }
                            for k, v in local_coarse_slots.items()
                        }
                    else:
                        sim._coarse_geo_slots = {
                            k: set(v) for k, v in local_coarse_slots.items()
                        }
                if local_inherited_outlying_slots is not None:
                    n_hh = sim.household.count
                    if (
                        proto_hh_count
                        and proto_hh_count > 0
                        and n_hh > proto_hh_count
                        and n_hh % proto_hh_count == 0
                    ):
                        copies = n_hh // proto_hh_count
                        sim._inherited_outlying_substate_slots = {
                            k: {
                                c * proto_hh_count + i for c in range(copies) for i in v
                            }
                            for k, v in local_inherited_outlying_slots.items()
                        }
                    else:
                        sim._inherited_outlying_substate_slots = {
                            k: set(v) for k, v in local_inherited_outlying_slots.items()
                        }
                if axis_targets_by_var_year or axis_targets_any_year:
                    resolve_simulation_geography(
                        sim,
                        axis_targets_by_var_year=axis_targets_by_var_year or None,
                        axis_targets_any_year=axis_targets_any_year or None,
                        proto_hh_count=proto_hh_count,
                        proto_supplied_var_years=(
                            local_post_supplied
                            if local_post_supplied is not None
                            else (proto_supplied_var_years or None)
                        ),
                        default_period=self.default_period,
                    )
                sim._us_geo_post_init_ready = True
                if use_staging:
                    _commit_staged_us_simulation(simulation, sim)
                    return simulation
            return sim
        except Exception:
            if use_staging:
                tax_benefit_system.simulation = prev_tbs_sim
            raise

    from policyengine_core.simulations.simulation import Simulation as CoreSimulation

    original_core_set_input = CoreSimulation.set_input

    def _record_core_non_text_county_fips(sim, p_obj) -> None:
        if "county_fips" not in sim.tax_benefit_system.variables:
            return
        cf_holder = sim.get_holder("county_fips")
        cf_arr = cf_holder.get_array(p_obj, sim.branch_name)
        if cf_arr is None or cf_arr.dtype.kind in "SU":
            return
        target_provider = _ensure_private_spm_provider(sim, copy_receipts=True)
        record = getattr(target_provider, "record_county_input_types", None)
        if record is not None:
            record(int(p_obj.start.year), cf_arr)

    def wrapped_core_set_input(self, variable_name, period, value):
        # US Simulation and Microsimulation prepare and apply geography in their
        # own set_input, so this hook skips them by class. It does not key on
        # _ltss_init_done: the LTCI builder wrappers set that flag on every
        # simulation the builder makes, core ones included.
        if (
            getattr(self, "_us_geo_post_init_ready", False)
            and not getattr(type(self), "_us_set_input_applies_geography", False)
            and getattr(self.tax_benefit_system, "_us_geography_spine", False)
            and not getattr(self, "_syncing_geo_input", False)
            and not getattr(self, "_loading_dataset", False)
            and variable_name in GEOGRAPHY_CONSTRAINT_VARIABLES
        ):
            prepared = prepare_post_init_geography_input(
                self, variable_name, period, value
            )
            if prepared is not None:
                if prepared.get("preserve_county_fips"):
                    preserved = prepared.get("preserved_county_fips_values")
                    if preserved is not None:
                        store_value = np.array(preserved, dtype=object)
                    elif isinstance(value, (list, tuple)):
                        store_value = np.array(value, dtype=object)
                    else:
                        store_value = value
                    original_core_set_input(self, variable_name, period, store_value)
                    _record_core_non_text_county_fips(self, prepared["period"])
                apply_post_init_geography_input(
                    self,
                    lambda vn, p, v: original_core_set_input(self, vn, p, v),
                    prepared,
                )
                return
        return original_core_set_input(self, variable_name, period, value)

    CoreSimulation.set_input = wrapped_core_set_input
    SimulationBuilder.build_from_variables = wrapped_build_from_variables
    SimulationBuilder.build_from_entities = wrapped_build_from_entities
    _GEOGRAPHY_SYNC_INSTALLED = True


def _canon_state_code_for_scoping(val: str) -> str:
    """Canonicalize a US state abbreviation, full name, numeric FIPS, or military code for scoping merge."""
    t = val.strip().upper()
    if not t or t == "UNKNOWN":
        return ""
    if t in MILITARY_POSTAL_STATE_NAMES:
        return MILITARY_POSTAL_STATE_NAMES[t]
    if "." in t:
        lead_s, _, frac_s = t.partition(".")
        if lead_s.isascii() and lead_s.isdigit() and frac_s and set(frac_s) == {"0"}:
            t = lead_s
    if t.isascii() and t.isdigit():
        return STATE_FIPS_TO_CODE.get(int(t), t)
    sf_m = STATE_CODE_TO_FIPS.get(t) or STATE_FULL_NAME_TO_FIPS.get(t.replace("_", " "))
    if sf_m is not None:
        return STATE_FIPS_TO_CODE.get(sf_m, t)
    return t


class USDatasetIdError(ValueError):
    """A US dataset's household ids cannot be matched exactly.

    Raised for a missing ``household_id`` column, a null, unhashable or
    repeated id, or an id found in no year. This is a dataset fault, not a
    conflict between geography inputs, so it is not a GeographyConflictError.
    """


def reconcile_us_household_frame_for_scoping(
    hh_df,
    year: int,
    requested_cols: Iterable[str] | None = None,
    *,
    multi_year_hh: Mapping[int, Any] | None = None,
):
    """Return a shallow copy of ``hh_df`` with US geography columns reconciled natively.

    Runs policyengine-us's own dataset loader + ``reconcile_dataset_geography`` on a
    minimal geography-only dataset (no tax/benefit formulas), guaranteeing 100% parity
    with native calculations for ``zip_code`` vs ``zcta``, ``three_digit_zip_code``,
    locality flags (``in_nyc``, etc.), ``county``/``state_code``, and anchorless
    military/territory rows.

    Multi-year scoping matches households by exact ``household_id`` and raises
    USDatasetIdError when the ids cannot be matched; geography that cannot
    share a block raises GeographyConflictError.
    """
    import pandas as pd

    from policyengine_us.data.dataset_schema import (
        USMultiYearDataset,
        USSingleYearDataset,
    )
    from policyengine_us.system import Microsimulation, system

    n_hh = len(hh_df)
    if n_hh == 0:
        return hh_df.copy()

    us_geo_vars = (
        set(GEOGRAPHY_CONSTRAINT_VARIABLES)
        | set(COUNTY_FLAG_CONDITIONS)
        | set(PLACE_FLAG_CONDITIONS)
        | set(STATE_FLAG_CONDITIONS)
        | {"block_geoid", "state_code_str", "state_name", "county_str"}
    )
    target_cols = (set(hh_df.columns) | set(requested_cols or ())) & us_geo_vars
    if not target_cols:
        return hh_df.copy()

    def _exact_household_ids(frame_df, yr: Any) -> list[Any]:
        """Return a frame's household ids as given, or raise.

        Multi-year scoping matches households by exact id: "1", "001" and 1
        are three households, and no type or zero-padding normalisation runs.
        Numeric ids keep Python equality, so 1, 1.0 and NumPy's 1 are one id
        (two of them in one frame are a repeat). Tightening that belongs to a
        US dataset id contract.
        """
        if "household_id" not in frame_df.columns:
            raise USDatasetIdError(
                f"household_id column missing from the {yr} US scoping frame; "
                "multi-year scoping matches households by exact household_id."
            )
        ids_as_given = frame_df["household_id"].to_numpy(dtype=object).tolist()
        seen_in_frame: set[Any] = set()
        for hid in ids_as_given:
            if (
                hid is None
                or not pd.api.types.is_hashable(hid)
                or (pd.api.types.is_scalar(hid) and bool(pd.isna(hid)))
            ):
                raise USDatasetIdError(
                    f"household_id={hid!r} in the {yr} US scoping frame is "
                    "null or unhashable; multi-year scoping matches households "
                    "by exact household_id."
                )
            if hid in seen_in_frame:
                raise USDatasetIdError(
                    f"household_id={hid!r} appears more than once in the {yr} "
                    "US scoping frame; multi-year scoping matches households "
                    "by exact household_id."
                )
            seen_in_frame.add(hid)
        return ids_as_given

    def _build_minimal_single(
        yr: int,
        frame,
        aligned_ids: list[Any] | None = None,
    ) -> USSingleYearDataset:
        df_f = pd.DataFrame(frame)
        if aligned_ids is not None:
            # The caller built aligned_ids from every year's exact ids, so
            # each id here is in it: rows move to their household's slot.
            df_f = df_f.copy()
            df_f.index = pd.Index(_exact_household_ids(df_f, yr), dtype=object)
            df_f = df_f.reindex(pd.Index(aligned_ids, dtype=object)).reset_index(
                drop=True
            )
            ids = np.arange(1, len(df_f) + 1, dtype=np.int64)
            df_f["household_id"] = ids
        else:
            df_f = df_f.reset_index(drop=True)
            ids = np.arange(1, len(df_f) + 1, dtype=np.int64)
        n_rows = len(df_f)
        bg_states_by_row: list[str] = [""] * n_rows
        if "block_geoid" in df_f.columns:
            for row_idx, raw_bg_v in enumerate(
                df_f["block_geoid"].to_numpy(dtype=object, na_value=None).tolist()
            ):
                if raw_bg_v is None or bool(pd.isna(raw_bg_v)):
                    continue
                if isinstance(raw_bg_v, (int, np.integer)) and not isinstance(
                    raw_bg_v, bool
                ):
                    iv = int(raw_bg_v)
                    if iv < 0:
                        raise GeographyConflictError(
                            f"Unknown or invalid block_geoid={raw_bg_v!r} in dataset."
                        )
                    bg_s = str(iv).zfill(15) if iv > 0 else ""
                elif isinstance(raw_bg_v, (float, np.floating)):
                    if not np.isfinite(raw_bg_v):
                        bg_s = ""
                    elif float(raw_bg_v).is_integer():
                        iv = int(raw_bg_v)
                        if iv < 0:
                            raise GeographyConflictError(
                                f"Unknown or invalid block_geoid={raw_bg_v!r} in dataset."
                            )
                        bg_s = str(iv).zfill(15) if iv > 0 else ""
                    else:
                        raise GeographyConflictError(
                            f"Unknown or invalid block_geoid={raw_bg_v!r} in dataset."
                        )
                else:
                    bg_s = (
                        raw_bg_v.decode("utf-8")
                        if isinstance(raw_bg_v, bytes)
                        else str(raw_bg_v)
                    ).strip()
                if len(bg_s) == 15 and bg_s.isascii() and bg_s.isdigit():
                    bg_states_by_row[row_idx] = STATE_FIPS_TO_CODE.get(
                        int(bg_s[:2]), ""
                    )
        hh_min: dict[str, Any] = {
            "household_id": ids,
            "household_weight": np.ones(n_rows, dtype=np.float64),
        }
        for col in df_f.columns:
            if col not in us_geo_vars or col not in system.variables:
                continue
            series = df_f[col]
            if series.isna().all():
                continue
            if col == "block_geoid":
                raw_items = series.to_numpy(dtype=object, na_value=None).tolist()
                norm_bgs = []
                for v in raw_items:
                    if v is None or bool(pd.isna(v)):
                        norm_bgs.append("")
                    elif isinstance(v, (int, np.integer)) and not isinstance(v, bool):
                        iv = int(v)
                        if iv < 0:
                            raise GeographyConflictError(
                                f"Unknown or invalid block_geoid={v!r} in dataset."
                            )
                        norm_bgs.append(str(iv).zfill(15) if iv > 0 else "")
                    elif isinstance(v, (float, np.floating)):
                        if not np.isfinite(v):
                            norm_bgs.append("")
                        elif float(v).is_integer():
                            iv = int(v)
                            if iv < 0:
                                raise GeographyConflictError(
                                    f"Unknown or invalid block_geoid={v!r} in dataset."
                                )
                            norm_bgs.append(str(iv).zfill(15) if iv > 0 else "")
                        else:
                            raise GeographyConflictError(
                                f"Unknown or invalid block_geoid={v!r} in dataset."
                            )
                    elif isinstance(v, bytes):
                        norm_bgs.append(v.decode("utf-8").strip())
                    else:
                        norm_bgs.append(str(v).strip())
                hh_min[col] = np.array(norm_bgs, dtype=object)
                continue
            if col == "state_code_str":
                raw_items = series.to_numpy(dtype=object, na_value=None).tolist()
                if "state_code_str" not in hh_min:
                    canon_scs = []
                    for v in raw_items:
                        s_v = (
                            v.decode("utf-8")
                            if isinstance(v, bytes)
                            else ("" if v is None or bool(pd.isna(v)) else str(v))
                        ).strip()
                        canon_scs.append(_canon_state_code_for_scoping(s_v))
                    hh_min["state_code_str"] = np.array(canon_scs, dtype=object)
                    continue
                merged_scs = []
                for row_idx, (cur_v, new_v) in enumerate(
                    zip(list(hh_min["state_code_str"]), raw_items, strict=True)
                ):
                    cur_s = (
                        cur_v.decode("utf-8")
                        if isinstance(cur_v, bytes)
                        else (
                            "" if cur_v is None or bool(pd.isna(cur_v)) else str(cur_v)
                        )
                    ).strip()
                    new_s = (
                        new_v.decode("utf-8")
                        if isinstance(new_v, bytes)
                        else (
                            "" if new_v is None or bool(pd.isna(new_v)) else str(new_v)
                        )
                    ).strip()
                    cur_canon = _canon_state_code_for_scoping(cur_s)
                    new_canon = _canon_state_code_for_scoping(new_s)
                    if cur_canon and new_canon and cur_canon != new_canon:
                        if bg_states_by_row[row_idx]:
                            merged_scs.append(bg_states_by_row[row_idx])
                            continue
                        raise GeographyConflictError(
                            f"Conflicting state_code_str={new_s!r} and {cur_s!r}."
                        )
                    merged_scs.append(cur_canon or new_canon)
                hh_min["state_code_str"] = np.array(merged_scs, dtype=object)
                continue
            var_def = system.variables[col]
            is_float_non_float_var = (
                pd.api.types.is_float_dtype(series.dtype)
                and var_def.value_type is not float
            )
            is_object_enum_var = getattr(
                var_def, "possible_values", None
            ) is not None and (
                pd.api.types.is_object_dtype(series.dtype)
                or pd.api.types.is_string_dtype(series.dtype)
            )
            if series.isna().any() or is_float_non_float_var or is_object_enum_var:
                raw_items = series.to_numpy(dtype=object, na_value=None).tolist()
                if col in ("state_code", "state_name"):
                    decoded = []
                    for v in raw_items:
                        if isinstance(v, (bool, np.bool_)):
                            raise GeographyConflictError(
                                f"Invalid boolean ordinal {v!r} for {col}."
                            )
                        if v is None or (
                            not isinstance(v, (str, bytes)) and bool(pd.isna(v))
                        ):
                            decoded.append("")
                        elif hasattr(v, "name"):
                            decoded.append(str(v.name))
                        elif isinstance(v, (int, np.integer)):
                            decoded.append(str(decode_us_enum_value(col, int(v))))
                        elif isinstance(v, (float, np.floating)):
                            if not np.isfinite(v) or not float(v).is_integer():
                                raise GeographyConflictError(
                                    f"Invalid non-integer ordinal {v!r} for {col}."
                                )
                            decoded.append(str(decode_us_enum_value(col, int(v))))
                        elif isinstance(v, bytes):
                            decoded.append(v.decode("utf-8"))
                        else:
                            decoded.append(str(v))
                    existing_scs = hh_min.get("state_code_str")
                    if existing_scs is None:
                        hh_min["state_code_str"] = np.array(
                            [_canon_state_code_for_scoping(s) for s in decoded],
                            dtype=object,
                        )
                    else:
                        merged_scs = []
                        for row_idx, (cur_v, new_v) in enumerate(
                            zip(list(existing_scs), decoded, strict=True)
                        ):
                            cur_s = (
                                cur_v.decode("utf-8")
                                if isinstance(cur_v, bytes)
                                else (
                                    ""
                                    if cur_v is None or bool(pd.isna(cur_v))
                                    else str(cur_v)
                                )
                            ).strip()
                            new_s = new_v.strip()
                            cur_canon = _canon_state_code_for_scoping(cur_s)
                            new_canon = _canon_state_code_for_scoping(new_s)
                            if cur_canon and new_canon and cur_canon != new_canon:
                                if bg_states_by_row[row_idx]:
                                    merged_scs.append(bg_states_by_row[row_idx])
                                    continue
                                raise GeographyConflictError(
                                    f"Conflicting {col}={new_s!r} and state_code_str={cur_s!r}."
                                )
                            merged_scs.append(cur_canon or new_canon)
                        hh_min["state_code_str"] = np.array(merged_scs, dtype=object)
                    continue
                if getattr(var_def, "possible_values", None) is not None:
                    members = getattr(var_def.possible_values, "_member_map_", {})
                    member_names = list(var_def.possible_values._member_names_)
                    fill_v = "UNKNOWN" if "UNKNOWN" in members else ""
                    if pd.api.types.is_numeric_dtype(
                        series.dtype
                    ) and not pd.api.types.is_bool_dtype(series.dtype):
                        unk_idx = (
                            member_names.index("UNKNOWN") if "UNKNOWN" in members else 0
                        )
                        encoded_ints = []
                        for v in raw_items:
                            if v is None or (
                                not isinstance(v, (str, bytes)) and bool(pd.isna(v))
                            ):
                                encoded_ints.append(unk_idx)
                            elif isinstance(v, (bool, np.bool_)):
                                raise GeographyConflictError(
                                    f"Invalid boolean ordinal {v!r} for {col}."
                                )
                            elif isinstance(v, (int, np.integer)) or (
                                isinstance(v, (float, np.floating))
                                and np.isfinite(v)
                                and float(v).is_integer()
                            ):
                                iv = int(v)
                                if iv < 0 or iv >= len(member_names):
                                    raise GeographyConflictError(
                                        f"Invalid enum ordinal {iv!r} for {col} "
                                        f"(expected 0..{len(member_names) - 1})."
                                    )
                                encoded_ints.append(iv)
                            else:
                                raise GeographyConflictError(
                                    f"Invalid non-integer ordinal {v!r} for {col}."
                                )
                        hh_min[col] = np.array(encoded_ints, dtype=np.int64)
                        continue
                    decoded_objs: list[str] = []
                    for v in raw_items:
                        if isinstance(v, (bool, np.bool_)):
                            raise GeographyConflictError(
                                f"Invalid boolean ordinal {v!r} for {col}."
                            )
                        if v is None or (
                            not isinstance(v, (str, bytes)) and bool(pd.isna(v))
                        ):
                            decoded_objs.append(fill_v)
                        elif hasattr(v, "name"):
                            decoded_objs.append(str(v.name))
                        elif isinstance(v, (int, np.integer)) or (
                            isinstance(v, (float, np.floating))
                            and np.isfinite(v)
                            and float(v).is_integer()
                        ):
                            iv = int(v)
                            if iv < 0 or iv >= len(member_names):
                                raise GeographyConflictError(
                                    f"Invalid enum ordinal {iv!r} for {col} "
                                    f"(expected 0..{len(member_names) - 1})."
                                )
                            decoded_objs.append(member_names[iv])
                        elif isinstance(v, (float, np.floating)):
                            raise GeographyConflictError(
                                f"Invalid non-integer ordinal {v!r} for {col}."
                            )
                        elif isinstance(v, bytes):
                            decoded_objs.append(v.decode("utf-8"))
                        else:
                            decoded_objs.append(str(v))
                    hh_min[col] = np.array(decoded_objs, dtype=object)
                    continue
                if var_def.value_type is int:
                    int_vals = []
                    for v in raw_items:
                        if v is None or bool(pd.isna(v)):
                            int_vals.append(0)
                        elif isinstance(v, (int, np.integer)) or (
                            isinstance(v, (float, np.floating))
                            and np.isfinite(v)
                            and float(v).is_integer()
                        ):
                            int_vals.append(int(v))
                        elif isinstance(v, (float, np.floating)):
                            raise GeographyConflictError(
                                f"Invalid non-integer value {v!r} for {col}."
                            )
                        else:
                            int_vals.append(int(str(v).strip()))
                    hh_min[col] = np.array(int_vals, dtype=np.int64)
                    continue
                if var_def.value_type is str:
                    hh_min[col] = np.array(
                        [
                            ""
                            if (v is None or bool(pd.isna(v)))
                            else (
                                str(int(v))
                                if isinstance(v, (float, np.floating))
                                and np.isfinite(v)
                                and float(v).is_integer()
                                else (
                                    v.decode("utf-8")
                                    if isinstance(v, bytes)
                                    else str(v)
                                )
                            )
                            for v in raw_items
                        ],
                        dtype=object,
                    )
                    continue
            hh_min[col] = series
        return USSingleYearDataset(
            time_period=int(yr),
            person=pd.DataFrame(
                {
                    "person_id": ids,
                    "person_household_id": ids,
                    "person_tax_unit_id": ids,
                    "person_family_id": ids,
                    "person_spm_unit_id": ids,
                    "person_marital_unit_id": ids,
                    "age": np.full(n_rows, 35, dtype=np.int32),
                }
            ),
            household=pd.DataFrame(hh_min),
            tax_unit=pd.DataFrame({"tax_unit_id": ids}),
            family=pd.DataFrame({"family_id": ids}),
            spm_unit=pd.DataFrame({"spm_unit_id": ids}),
            marital_unit=pd.DataFrame({"marital_unit_id": ids}),
        )

    target_surrogate = np.arange(1, n_hh + 1, dtype=np.int64)
    if multi_year_hh and len(multi_year_hh) > 1 and int(year) in multi_year_hh:
        # Align every annual frame by exact household_id before building
        # USMultiYearDataset, so reordered rows never cross-contaminate
        # households. A household may be absent from some years (its rows stay
        # empty there); a missing column, a null or repeated id, or a target
        # id found in no year raises.
        aligned_id_list: list[Any] = []
        seen_ids: set[Any] = set()
        for yr_k, frm in sorted(multi_year_hh.items()):
            for hid in _exact_household_ids(pd.DataFrame(frm), yr_k):
                if hid not in seen_ids:
                    seen_ids.add(hid)
                    aligned_id_list.append(hid)
        exact_pos = {hid: idx + 1 for idx, hid in enumerate(aligned_id_list)}
        target_ids = _exact_household_ids(hh_df, year)
        for hid in target_ids:
            if hid not in exact_pos:
                raise USDatasetIdError(
                    f"household_id={hid!r} in the {year} US scoping frame "
                    "matches no household_id in multi_year_hh; scoping matches "
                    "households by exact household_id."
                )
        target_surrogate = np.array(
            [exact_pos[hid] for hid in target_ids], dtype=np.int64
        )
        ds_obj: Any = USMultiYearDataset(
            datasets=[
                _build_minimal_single(int(yr_k), frm, aligned_ids=aligned_id_list)
                for yr_k, frm in sorted(multi_year_hh.items())
            ]
        )
    else:
        ds_obj = USMultiYearDataset(datasets=[_build_minimal_single(int(year), hh_df)])

    ms = Microsimulation(dataset=ds_obj)
    order = pd.Index(ms.populations["household"].ids).get_indexer(target_surrogate)
    out = hh_df.copy()
    for col in sorted(target_cols):
        if col not in ms.tax_benefit_system.variables:
            continue
        calc = ms.calculate(col, int(year))
        vals = np.asarray(calc)[order]
        var_def = ms.tax_benefit_system.variables[col]
        if (
            col in out.columns
            and pd.api.types.is_numeric_dtype(out[col].dtype)
            and getattr(var_def, "possible_values", None) is not None
        ):
            encoded = var_def.possible_values.encode(vals)
            out[col] = np.asarray(encoded.view(np.ndarray), dtype=np.int64)
        elif col in (
            "county_fips",
            "zip_code",
            "zcta",
            "three_digit_zip_code",
            "tract_geoid",
            "block_geoid",
        ):
            pad_width = {
                "county_fips": 5,
                "zip_code": 5,
                "zcta": 5,
                "three_digit_zip_code": 3,
                "tract_geoid": 11,
                "block_geoid": 15,
            }[col]
            canon_vals = []
            for v in vals.tolist():
                if isinstance(v, (float, np.floating)):
                    if not np.isfinite(v):
                        s = ""
                    elif float(v).is_integer():
                        s = str(int(v))
                    else:
                        s = _clean_geo_str(v)
                elif isinstance(v, (int, np.integer)) and not isinstance(v, bool):
                    s = str(int(v))
                else:
                    s = _clean_geo_str(v)
                if s and s.isascii() and s.isdigit():
                    canon_vals.append("" if int(s) == 0 else s.zfill(pad_width))
                else:
                    canon_vals.append(s)
            out[col] = np.array(canon_vals, dtype=object)
        else:
            out[col] = vals
    return out


def coarse_geo_row_indices(simulation: Any, period: Any) -> set[int]:
    """Return household row indices whose geography in `period` is coarse-only."""
    coarse_slots = getattr(simulation, "_coarse_geo_slots", None) or {}
    if not coarse_slots:
        return set()
    req_yr = int(period.start.year)
    req_yr_str = str(req_yr)
    if req_yr_str in coarse_slots:
        return set(coarse_slots[req_yr_str])
    numeric_coarse_years = sorted(
        (int(y), y) for y in coarse_slots if y.isdigit() and int(y) <= req_yr
    )
    if numeric_coarse_years:
        return set(coarse_slots[numeric_coarse_years[-1][1]])
    return set(coarse_slots.get("__scalar__", ()))


def effective_fine_block_geoid(entity: Any, period: Any) -> np.ndarray:
    """Return `block_geoid` blanked for rows whose geography is coarse-only."""
    is_household = getattr(getattr(entity, "entity", None), "key", None) == "household"
    blocks = np.asarray(
        entity("block_geoid", period)
        if is_household
        else entity.household("block_geoid", period),
        dtype=object,
    ).copy()
    coarse = coarse_geo_row_indices(entity.simulation, period)
    if not coarse:
        return blocks
    if is_household:
        for idx in coarse:
            if 0 <= idx < len(blocks):
                blocks[idx] = ""
        return blocks
    hh_pop = entity.simulation.populations["household"]
    hh_idx_by_entity = entity.value_from_first_person(hh_pop.members_entity_id)
    mask = np.isin(hh_idx_by_entity, list(coarse))
    blocks[mask] = ""
    return blocks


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
    "USDatasetIdError",
    "coarse_geo_row_indices",
    "county_enum_to_fips",
    "decode_us_enum_value",
    "default_ca_block_geoid",
    "effective_fine_block_geoid",
    "is_coarse_us_geo_constraints",
    "install_geography_spine_sync",
    "load_block_spine",
    "lookup_blocks",
    "resolve_block_geoid",
    "resolve_simulation_geography",
    "resolve_situation_geography",
]
