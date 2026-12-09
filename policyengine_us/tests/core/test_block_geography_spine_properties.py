"""Properties of the US block geography resolver.

``resolve_block_geoid`` intersects the populated 2020 Census blocks that carry
every supplied code and returns the lowest block GEOID in that set, or raises
GeographyConflictError when the set is empty. Hypothesis draws populated
counties in the 50 states and DC from the packaged spine and takes each
county's anchor block. For every draw:

1. The block's own codes, as the resolver reports them for that block, resolve
   to a set that contains it: the block resolves to itself, and any non-empty
   subset of its state, county and ZCTA resolves to a block with those codes
   that is no higher than it.
2. Resolution is deterministic: the same codes, given again or in another key
   order, give the same result.
3. A state paired with a county or block of another state raises
   GeographyConflictError.
4. Multi-year scoping matches households by exact id: a target id found in
   no year, another spelling of an existing id ("7" or "007" for 7), a
   repeated id or a missing household_id column raises USDatasetIdError,
   not GeographyConflictError, before any simulation is built.

Territories and Armed Forces codes have their own passthrough rules and are
covered by the example tests in test_block_geography_spine.py.
"""

from functools import lru_cache

import numpy as np
import pandas as pd
import pytest
from hypothesis import HealthCheck, assume, given, settings
from hypothesis import strategies as st

from policyengine_us.tools.geography.block_resolver import (
    STATE_FIPS_TO_CODE,
    GeographyConflictError,
    USDatasetIdError,
    load_block_spine,
    lookup_blocks,
    reconcile_us_household_frame_for_scoping,
    resolve_block_geoid,
)

# Each example resolves against the full spine a few times, so there are few.
SETTINGS = dict(
    max_examples=15,
    deadline=None,
    derandomize=True,
    suppress_health_check=[HealthCheck.too_slow],
)
STATES_AND_DC = frozenset(fips for fips in STATE_FIPS_TO_CODE if 1 <= fips <= 56)
county_indices = st.integers(min_value=0, max_value=1_000_000)


@lru_cache(maxsize=1)
def _populated_counties() -> tuple[int, ...]:
    spine = load_block_spine()
    counties = np.unique(spine.int_columns["county_fips"][spine.populated_mask])
    return tuple(int(c) for c in counties if int(c) // 1000 in STATES_AND_DC)


def _county(index: int) -> int:
    counties = _populated_counties()
    return counties[index % len(counties)]


def _anchor(county: int) -> str:
    return resolve_block_geoid({"county_fips": f"{county:05d}"}).block_geoid


def _zcta(block: str) -> str:
    return str(lookup_blocks(np.array([block], dtype=str)).zcta[0] or "")


def _own_codes(block: str) -> dict[str, str]:
    resolved = resolve_block_geoid({"block_geoid": block})
    assert resolved.block_geoid == block
    codes = {"state_code": resolved.state_code, "county_fips": resolved.county_fips}
    if _zcta(block):
        codes["zcta"] = _zcta(block)
    return codes


@settings(**SETTINGS)
@given(county_indices, st.data())
def test_a_blocks_own_codes_resolve_to_a_set_that_contains_it(index, data):
    block = _anchor(_county(index))
    codes = _own_codes(block)
    keys = data.draw(st.lists(st.sampled_from(sorted(codes)), min_size=1, unique=True))
    resolved = resolve_block_geoid({key: codes[key] for key in keys})
    # The resolver returns the lowest block in the set, so a result above the
    # block would mean the block was not in it.
    assert resolved.block_geoid <= block
    if "state_code" in keys:
        assert resolved.state_code == codes["state_code"]
    if "county_fips" in keys:
        assert resolved.county_fips == codes["county_fips"]
    if "zcta" in keys:
        assert _zcta(resolved.block_geoid) == codes["zcta"]


@settings(**SETTINGS)
@given(county_indices, st.data())
def test_resolution_is_deterministic_in_any_key_order(index, data):
    codes = _own_codes(_anchor(_county(index)))
    keys = data.draw(st.lists(st.sampled_from(sorted(codes)), min_size=1, unique=True))
    first = resolve_block_geoid({key: codes[key] for key in keys})
    again = resolve_block_geoid({key: codes[key] for key in keys})
    reordered = resolve_block_geoid({key: codes[key] for key in reversed(keys)})
    assert first == again == reordered


@settings(**SETTINGS)
@given(county_indices, county_indices)
def test_codes_from_two_states_raise(first_index, second_index):
    first, second = _county(first_index), _county(second_index)
    assume(first // 1000 != second // 1000)
    state = STATE_FIPS_TO_CODE[first // 1000]
    with pytest.raises(GeographyConflictError):
        resolve_block_geoid({"state_code": state, "county_fips": f"{second:05d}"})
    with pytest.raises(GeographyConflictError):
        resolve_block_geoid({"state_code": state, "block_geoid": _anchor(second)})


def _frame(ids) -> pd.DataFrame:
    return pd.DataFrame(
        {"household_id": pd.Series(ids, dtype=object), "state_fips": [6] * len(ids)}
    )


def _scope(target: pd.DataFrame, years: dict) -> pd.DataFrame:
    # Requesting state_name keeps the function off its early return for frames
    # with no geography column; the id checks run before any simulation.
    return reconcile_us_household_frame_for_scoping(
        target, 2026, {"state_name"}, multi_year_hh=years
    )


def _raises_id_error(target: pd.DataFrame, years: dict, match: str) -> None:
    # An id fault must not be catchable as a geography conflict.
    with pytest.raises(USDatasetIdError, match=match) as raised:
        _scope(target, years)
    assert not isinstance(raised.value, GeographyConflictError)


@settings(max_examples=50, deadline=None, derandomize=True)
@given(st.lists(st.integers(1, 10**9), min_size=1, max_size=5, unique=True))
def test_scoping_matches_household_ids_exactly(ids):
    years = {2025: _frame(ids), 2026: _frame(ids)}
    for target_ids in (
        [max(ids) + 1],
        [str(ids[0])],
        [str(ids[0]).zfill(12)],
    ):
        _raises_id_error(_frame(target_ids), years, "household_id")
    _raises_id_error(
        _frame(ids),
        {2025: _frame(ids + ids[:1]), 2026: _frame(ids)},
        "more than once",
    )
    _raises_id_error(_frame(ids).drop(columns="household_id"), years, "column missing")
