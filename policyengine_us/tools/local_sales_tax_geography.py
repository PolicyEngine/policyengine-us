"""Resolve household geography consistently for the local sales tax lookups."""

from dataclasses import dataclass
from functools import lru_cache

import numpy as np
import pandas as pd

from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
    state_fips_by_state_code,
)
from policyengine_us.tools.local_sales_tax_rates import locality_place_counties
from policyengine_us.tools.period_branch import _input_keys, _is_known


@dataclass(frozen=True)
class SalesTaxLocation:
    state_code: pd.Series
    county_fips: pd.Series
    place_fips: pd.Series
    place_geoid: pd.Series
    block_known: pd.Series


def _stored_input(simulation, holder, period, keys):
    """Whether the first readable stored value is a supplied input."""
    name = holder.variable.name
    for branch in simulation._get_visible_branch_names():
        if holder._get_array_from_storage(period, branch) is None:
            continue
        # Match get_array's first live branch: a nearer calculated cache
        # must not acquire the provenance of an ancestor's supplied input.
        if (name, branch, period) not in keys:
            return False
        # Newer Core also distinguishes a cache write that replaced an input
        # at the same key. The registry and exact stored value are available
        # throughout the supported Core versions.
        is_input = getattr(holder, "_is_input", None)
        if is_input is not None and not is_input(period, branch):
            return False
        return True
    return False


def _supplied_input(household, period, name):
    """Read supplied values without treating calculated defaults as inputs.

    Core >= 3.32.27 records supplied inputs and the branch ancestry. Access
    the variable through the household as well so Core tracks the formula's
    dependency, including when an input is supplied after this calculation.
    """
    simulation = household.simulation
    holder = simulation.get_holder(name)
    values = household(name, period)
    # Yonkers has no formula and defaults to false: a true value comes from
    # an entered flag, including Core's carryover of an earlier year's input.
    if not holder.variable.formulas:
        return values
    keys = _input_keys(simulation)
    if _stored_input(simulation, holder, period, keys):
        return values
    if name in ("in_yonkers", "in_nyc"):
        # Explicit city flags entered for an earlier year carry forward when
        # no newer input overrides them on this branch.
        if any(
            key_name == name and key_period == period
            for key_name, _, key_period in keys
        ):
            return None
        source_periods = sorted(
            {
                p
                for key_name, _, p in keys
                if key_name == name and p.start < period.start
            },
            key=lambda p: (p.start, p.stop, str(p)),
            reverse=True,
        )
        for source_period in source_periods:
            if not _is_known(simulation, name, source_period):
                continue
            if not _stored_input(simulation, holder, source_period, keys):
                return None
            return household(name, source_period)
    if name in ("county", "county_fips") and simulation.is_over_dataset:
        # The county formula carries stored county data into later dataset
        # years. Core caches that result as calculated, not as a new input.
        # A calculated value shadowing an input for this year still wins.
        if any(
            key_name == name and key_period == period
            for key_name, _, key_period in keys
        ):
            return None
        source_periods = sorted(
            {
                p
                for key_name, _, p in keys
                if key_name == name and p.start < period.start
            },
            key=lambda p: (p.start, p.stop, str(p)),
            reverse=True,
        )
        for source_period in source_periods:
            if not _is_known(simulation, name, source_period):
                continue
            if not _stored_input(simulation, holder, source_period, keys):
                return None
            supplied = household(name, source_period)
            return values if np.array_equal(values, supplied) else None
    return None


@lru_cache(maxsize=None)
def _county_fips_by_enum():
    counties = load_county_fips_dataset()
    enum = map_county_string_to_enum(counties["county_name"], counties["state"])
    # UNKNOWN has enum index 0 and must never become a geographic signal.
    return pd.Series(counties["county_fips"].to_numpy(), index=enum).loc[
        lambda values: (values.index != 0) & ~values.index.duplicated()
    ]


@lru_cache(maxsize=None)
def _county_fips_codes():
    return pd.Index(load_county_fips_dataset()["county_fips"])


def sales_tax_location(household, period):
    state = pd.Series(household("state_code_str", period)).astype(str)
    state_fips = state.map(state_fips_by_state_code()).fillna("")
    supplied_county_fips = _supplied_input(household, period, "county_fips")
    if supplied_county_fips is not None:
        county = (
            pd.Series(np.asarray(supplied_county_fips))
            .astype(str)
            .str.strip()
            .str.replace(r"^(\d+)\.0+$", r"\1", regex=True)
        )
    else:
        county = pd.Series([""] * len(state), index=state.index, dtype=str)
    county = county.where(county.str.fullmatch(r"\d{1,5}"), "").str.zfill(5)
    valid_counties = _county_fips_codes()
    county = county.where(
        (county.str[:2] == state_fips) & county.isin(valid_counties), ""
    )
    block = pd.Series(household("block_geoid", period)).astype(str)
    block_known = (
        block.str.fullmatch(r"\d{15}")
        & (block.str[:2] == state_fips)
        & block.str[:5].isin(valid_counties)
    )
    county = county.where(county != "", block.str[:5].where(block_known, ""))

    if (county == "").any():
        supplied_county = _supplied_input(household, period, "county")
        if supplied_county is not None:
            enum_county = (
                pd.Series(np.asarray(supplied_county))
                .map(_county_fips_by_enum())
                .fillna("")
            )
            enum_county = enum_county.where(enum_county.str[:2] == state_fips, "")
            county = county.where(county != "", enum_county)

    if (county == "").any():
        supplied_county_str = _supplied_input(household, period, "county_str")
        if supplied_county_str is not None:
            from policyengine_us.tools.geography.block_resolver import (
                _county_lookup_tables,
            )

            name_to_fips, value_to_fips, _ = _county_lookup_tables()
            str_counties = []
            for raw_cs in np.asarray(supplied_county_str).tolist():
                cs_s = (
                    raw_cs.decode("utf-8")
                    if isinstance(raw_cs, bytes)
                    else str(raw_cs or "")
                ).strip()
                upper = cs_s.upper()
                mapped = (
                    name_to_fips.get(upper) or value_to_fips.get(upper)
                    if upper and upper != "UNKNOWN"
                    else None
                )
                str_counties.append(mapped or "")
            str_county_series = pd.Series(str_counties, index=state.index, dtype=str)
            str_county_series = str_county_series.where(
                (str_county_series.str[:2] == state_fips)
                & str_county_series.isin(valid_counties),
                "",
            )
            county = county.where(county != "", str_county_series)

    place = pd.Series(household("place_fips", period)).astype(str)
    is_geoid = place.str.fullmatch(r"\d{7}")
    geoid_in_state = is_geoid & (place.str[:2] == state_fips)
    # Keep the state prefix long enough to reject an out-of-state GEOID.
    place = place.where(~is_geoid, place.str[2:].where(geoid_in_state, ""))
    place = place.where(place.str.fullmatch(r"\d{1,5}"), "").str.zfill(5)
    place = place.where(place != "00000", "")
    _FLAG_EXPECTED_COUNTIES = {
        "in_nyc": frozenset({"36005", "36047", "36061", "36081", "36085"}),
        "in_yonkers": frozenset({"36119"}),
    }
    sim = household.simulation
    sim_input_keys = _input_keys(sim)
    county_at_period = any(
        _stored_input(sim, sim.get_holder(v), period, sim_input_keys)
        for v in ("county_fips", "county", "county_str")
        if v in sim.tax_benefit_system.variables
    )
    place_at_period = (
        "place_fips" in sim.tax_benefit_system.variables
        and _stored_input(sim, sim.get_holder("place_fips"), period, sim_input_keys)
    )
    for flag, code in (("in_nyc", "51000"), ("in_yonkers", "84000")):
        if (state == "NY").any():
            supplied_flag = _supplied_input(household, period, flag)
            if supplied_flag is not None:
                flag_at_period = _stored_input(
                    sim, sim.get_holder(flag), period, sim_input_keys
                )
                inferred = (state == "NY") & np.asarray(supplied_flag, dtype=bool)
                if not flag_at_period:
                    inferred = inferred & ~block_known
                    if place_at_period:
                        inferred = inferred & ((place == "") | (place == code))
                    if county_at_period:
                        allowed_counties = _FLAG_EXPECTED_COUNTIES[flag]
                        inferred = inferred & (
                            (county == "") | county.isin(allowed_counties)
                        )
                place = place.where(~inferred, code)
                if inferred.any():
                    # An explicit post-init city flag override (e.g. set_input
                    # on a branch) supersedes a coarse block's default county.
                    county = county.where(~inferred, "")
    place_geoid = (state_fips + place).where(place != "", "")
    missing_county = county == ""
    if missing_county.any():
        county.loc[missing_county] = (
            place_geoid[missing_county].map(locality_place_counties()).fillna("")
        )
    return SalesTaxLocation(state, county, place, place_geoid, block_known)
