"""Let ``state_fips`` decide which state a dataset's household lives in.

A microdata file can place a household through several columns, and a run can
change only one of them: a simulated instrument keeps each family and sets
``state_fips`` to one state after another. What the file still says about the
old state would then contradict it. Reading those columns as they stand gives
the wrong rules without saying so (a county's SPM threshold with another state's
taxes, or a stored ``state_code`` that keeps the old state altogether) or crashes
a county-keyed parameter lookup.

So ``state_fips`` wins. A state label that disagrees takes the value
``state_fips`` implies, and local geography that sits outside the state becomes
unknown for that household, as if the file had never given it. A logged warning
says so, because the same contradiction can also mean a damaged file. Each year
answers for what it reads, including what it carries from another year: a
county stored for 2024 still sits in 2025 when ``state_fips`` changes between
them.
"""

from functools import lru_cache
import logging

import numpy as np
import pandas as pd

from policyengine_us.model_api import STATES
from policyengine_us.tools.geography.county_helpers import (
    load_county_fips_dataset,
    map_county_string_to_enum,
)
from policyengine_us.variables.household.demographic.geographic.county.county import (
    county_input_period,
)
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)
from policyengine_us.variables.household.demographic.geographic.county.first_county_in_state import (
    first_county_by_state,
)
from policyengine_us.variables.household.demographic.geographic.state_name import (
    STATE_NAME_BY_FIPS,
)
from policyengine_us.variables.household.demographic.geographic.state_group import (
    StateGroup,
)

STATE_LABELS = ("state_code", "state_name", "state_code_str")
GEOID_LENGTHS = {
    "county_fips": 5,
    "place_fips": 7,
    "tract_geoid": 11,
    "block_geoid": 15,
}
COUNTY_NAMES = ("county", "county_str")
NY_LOCALITY_FLAGS = ("in_nyc", "in_ny_mctd_zone_2", "in_yonkers")
# Local geography that names its state, and so can contradict state_fips.
STATE_NAMING_GEOGRAPHY = (
    *GEOID_LENGTHS,
    *COUNTY_NAMES,
    "congressional_district_geoid",
    *NY_LOCALITY_FLAGS,
)
# Values tied to a place that do not name its state. These cannot contradict
# state_fips on their own, and go with the columns above when they do.
OTHER_LOCAL_GEOGRAPHY = (
    "average_home_energy_use_in_state",
    "cbsa_code",
    "puma",
    "sldl",
    "sldu",
    "vtd",
    "zcta",
    "zip_code",
)
# A stored value hides its variable's formula, so a stored copy of what the
# model derives from local geography goes with that geography, and one of what
# it derives from the state goes if it disagrees with state_fips.
DERIVED_FROM_LOCAL_GEOGRAPHY = (
    "in_ny_mctd_zone_2",
    "in_nyc",
    "medicaid_rating_area",
    "three_digit_zip_code",
)
DERIVED_FROM_STATE = (
    *STATES,
    "first_county_in_state",
    "spm_unit_state_fips",
    "state_group",
    "state_group_str",
    "tax_unit_state",
)

NO_STATE = 0
STATE_CODE_BY_FIPS = {fips: name.name for fips, name in STATE_NAME_BY_FIPS.items()}
FIPS_BY_STATE_CODE = {code: fips for fips, code in STATE_CODE_BY_FIPS.items()}
STATE_CODE_LOOKUP = np.full(max(STATE_CODE_BY_FIPS) + 1, "", dtype=object)
STATE_CODE_LOOKUP[list(STATE_CODE_BY_FIPS)] = list(STATE_CODE_BY_FIPS.values())


def _stored(simulation, name):
    """Map each period of ``name`` to the array this simulation stores for it."""
    holder = simulation.get_holder(name)
    arrays = {}
    for period in holder.get_input_periods(simulation.branch_name):
        array = holder.get_array(period, simulation.branch_name)
        if array is not None:
            arrays[period] = array
    return arrays


def _as_text(values):
    """Enum names or stored strings as an object array of ``str``."""
    if hasattr(values, "decode_to_str"):
        values = values.decode_to_str()
    return np.array(
        [value.decode() if isinstance(value, bytes) else value for value in values],
        dtype=object,
    )


def _in_force(arrays, period):
    """The array ``period`` reads from ``arrays``, carried forward."""
    if period in arrays:
        return arrays[period]
    earlier = [known for known in arrays if known.start <= period.start]
    if earlier:
        return arrays[max(earlier, key=lambda known: known.start)]
    return None


def _read_at(name, arrays, period):
    """The stored array ``period`` reads for the variable ``name``, if any."""
    if name == "county":
        return arrays.get(county_input_period(arrays, period))
    if name in DERIVED_FROM_LOCAL_GEOGRAPHY:
        return arrays.get(period)
    return _in_force(arrays, period)


def _geoid_text(value):
    """Represent a stored GEOID as text before checking its width."""
    if isinstance(value, bytes):
        value = value.decode()
    if pd.isna(value):
        return ""
    return str(value).removesuffix(".0")


def _is_geoid(value, length):
    """Whether ``value`` is a complete GEOID: digits, as text, at full length."""
    return isinstance(value, str) and len(value) == length and value.isdigit()


def _state_named_by(name, value):
    """The state FIPS code a stored value names, or ``NO_STATE`` if none."""
    if name in COUNTY_NAMES:
        if isinstance(value, bytes):
            value = value.decode()
        if not isinstance(value, str):
            return NO_STATE
        # "LOS_ANGELES_COUNTY_CA" names California; "UNKNOWN" names nothing.
        return FIPS_BY_STATE_CODE.get(value.rsplit("_", 1)[-1], NO_STATE)
    text = _geoid_text(value)
    if name == "place_fips" and len(text) <= 5:
        return NO_STATE
    geoid = text.zfill(GEOID_LENGTHS[name])
    return int(geoid[:2]) if _is_geoid(geoid, GEOID_LENGTHS[name]) else NO_STATE


def _outside_state(name, values, state):
    """Whether each household's stored value sits outside its state."""
    if name in NY_LOCALITY_FLAGS:
        return np.asarray(values, dtype=bool) & (state != FIPS_BY_STATE_CODE["NY"])
    if name == "congressional_district_geoid":
        values = np.asarray(values)
        return (values > 0) & (values // 100 != state)
    if hasattr(values, "decode_to_str"):
        values = values.decode_to_str()
    codes, distinct = pd.factorize(
        np.asarray(values, dtype=object), use_na_sentinel=False
    )
    named = np.array([_state_named_by(name, value) for value in distinct])[codes]
    return (named != NO_STATE) & (named != state)


def _align_state_labels(simulation, states):
    """Overwrite stored state labels that disagree with ``state_fips``."""
    corrected = set()
    for name in STATE_LABELS:
        for period, values in _stored(simulation, name).items():
            state = _in_force(states, period)
            if state is None:
                continue
            expected = STATE_CODE_LOOKUP[state]
            if (_as_text(values) != expected).any():
                simulation.set_input(name, period, expected)
                corrected.add(name)
    return corrected


def _delete_geography_input(simulation, name, period):
    holder = simulation.get_holder(name)
    for branch in simulation._get_visible_branch_names():
        holder.delete_arrays(period, branch)


def _drop_stale_state_results(simulation, states):
    """Let formulas run when a stored result disagrees with the state."""
    for name in DERIVED_FROM_STATE:
        for period, values in _stored(simulation, name).items():
            state = _in_force(states, period)
            if state is None:
                continue
            code = STATE_CODE_LOOKUP[state]
            if name in STATES:
                expected = code == name
            elif name in ("state_group", "state_group_str"):
                expected = np.where(
                    np.isin(code, list(StateGroup.__members__)), code, "CONTIGUOUS_US"
                )
            elif name == "first_county_in_state":
                expected = _fallback_counties(code)
            else:
                entity = simulation.get_holder(name).variable.entity.key
                person_values = simulation.household.project(
                    state if name == "spm_unit_state_fips" else code
                )
                expected = simulation.populations[entity].value_from_first_person(
                    person_values
                )
            if not np.array_equal(_as_text(values), expected):
                _delete_geography_input(simulation, name, period)


def _fallback_counties(codes):
    first_counties = first_county_by_state()
    return np.array([first_counties.get(code, County.UNKNOWN).name for code in codes])


@lru_cache(maxsize=1)
def _county_names_by_fips():
    counties = load_county_fips_dataset()
    encoded = map_county_string_to_enum(counties["county_name"], counties["state"])
    return pd.Series(
        np.asarray(County._member_names_)[encoded], index=counties["county_fips"]
    )


def _county_replacements(inputs, period, state, masks):
    """Find an agreeing county observation before using a state fallback."""
    observed = np.full(len(state), "UNKNOWN", dtype=object)
    fips = _read_at("county_fips", inputs["county_fips"], period)
    if fips is not None:
        known = pd.Series(_as_text(fips)).astype(str).map(_county_names_by_fips())
        observed = (
            known.where(~masks["county_fips"]).fillna("UNKNOWN").to_numpy(copy=True)
        )
    for name in reversed(COUNTY_NAMES):
        values = _read_at(name, inputs[name], period)
        if values is not None:
            text = _as_text(values)
            known = pd.Series(text).isin(County.__members__) & (text != "UNKNOWN")
            observed = np.where(known & ~masks[name], text, observed)
    missing = observed == "UNKNOWN"
    observed[missing] = _fallback_counties(STATE_CODE_LOOKUP[state[missing]])
    return observed, missing


def _align_local_geography(simulation, inputs, period, outside, state, masks):
    """Keep original observations wherever they agree with the state."""
    counties, missing = _county_replacements(inputs, period, state, masks)
    for name, arrays in inputs.items():
        if name in DERIVED_FROM_LOCAL_GEOGRAPHY:
            continue
        values = _read_at(name, arrays, period)
        rows = masks.get(name, outside)
        if name == "county_is_imputed":
            imputed = outside & missing
            replaced = imputed if values is None else values | imputed
        elif values is None:
            continue
        elif name in COUNTY_NAMES:
            # The stored value overrides the county formula's fallback.
            replaced = _as_text(values)
            replaced[rows] = counties[rows]
        else:
            variable = simulation.tax_benefit_system.get_variable(name)
            replaced = np.array(values, copy=True)
            replaced[rows] = variable.default_value
        current = _read_at(name, _stored(simulation, name), period)
        if name == "county":
            current = None if current is None else _as_text(current)
        if current is None and name == "county_is_imputed" and not replaced.any():
            continue
        if not np.array_equal(current, replaced):
            simulation.set_input(name, period, replaced)

    if outside.any():
        for name in DERIVED_FROM_LOCAL_GEOGRAPHY:
            values = inputs[name].get(period)
            if values is None:
                continue
            _delete_geography_input(simulation, name, period)
            if not outside.all():
                calculated = simulation.calculate(name, period)
                simulation.set_input(
                    name, period, np.where(outside, calculated, values)
                )


def _reconcile(simulation, states):
    """Apply ``state_fips`` to one simulation and report what changed."""
    corrected_labels = _align_state_labels(simulation, states)
    _drop_stale_state_results(simulation, states)
    inputs = {
        name: _stored(simulation, name)
        for name in dict.fromkeys(
            (
                *STATE_NAMING_GEOGRAPHY,
                *OTHER_LOCAL_GEOGRAPHY,
                *DERIVED_FROM_LOCAL_GEOGRAPHY,
                "county_is_imputed",
            )
        )
    }
    # Reconcile each input year from the original observations. A write for
    # one year must not erase the evidence that a later year reads.
    periods = set(states)
    for arrays in inputs.values():
        periods.update(arrays)
    # Preserve what earlier years read if the latest observation is about
    # to be replaced. The loop still checks the copy against each year's state.
    county = inputs["county"]
    first_state = min(states, key=lambda period: period.start, default=None)
    if (
        county
        and first_state is not None
        and first_state.start < min(period.start for period in county)
    ):
        latest = county_input_period(county)
        if _outside_state("county", county[latest], _in_force(states, latest)).any():
            simulation.set_input("county", first_state, _as_text(county[latest]))
    forgotten = {}
    conflicting = set()
    previously_outside = False
    for period in sorted(periods, key=lambda period: period.start):
        state = _in_force(states, period)
        if state is None:
            continue
        outside = np.zeros(len(state), dtype=bool)
        masks = {}
        for name in STATE_NAMING_GEOGRAPHY:
            values = _read_at(name, inputs[name], period)
            if values is not None:
                contradicts = _outside_state(name, values, state)
                masks[name] = contradicts
                if contradicts.any():
                    conflicting.add(name)
                outside |= contradicts
        count = int(outside.sum())
        if count:
            forgotten[period] = count
        if count or previously_outside:
            _align_local_geography(simulation, inputs, period, outside, state, masks)
        previously_outside = bool(count)
    return corrected_labels, conflicting, forgotten


def _span(periods):
    """Name a run of periods compactly: ``2024`` or ``2024 to 2036``."""
    ordered = sorted(str(period) for period in periods)
    return ordered[0] if len(ordered) == 1 else f"{ordered[0]} to {ordered[-1]}"


def _warn_if_state_changes_between_years(states):
    """Say when a household's state differs between a dataset's years."""
    ordered = sorted(states, key=lambda period: period.start)
    changes = sum(
        np.asarray(states[earlier]) != np.asarray(states[later])
        for earlier, later in zip(ordered, ordered[1:])
    )
    if np.any(changes):
        logging.warning(
            f"state_fips changes between {_span(ordered)} for "
            f"{int(np.count_nonzero(changes)):,} household(s). Each year reads "
            "its own column, so a state set for one year leaves the others as "
            "they were."
        )


@lru_cache(maxsize=1)
def _known_county_fips():
    return frozenset(load_county_fips_dataset()["county_fips"])


def _warn_about_county_codes(simulation):
    """Say when ``county_fips`` cannot give a household its county."""
    held = {
        value.decode() if isinstance(value, bytes) else value
        for values in _stored(simulation, "county_fips").values()
        for value in pd.unique(np.asarray(values, dtype=object))
        if not pd.isna(value) and value != ""
    }
    text = {value for value in held if isinstance(value, str)}
    if text != held:
        logging.warning(
            "county_fips holds numbers, not five-digit text. County-keyed "
            "rules use the first county in the state for any code that lost "
            "a leading zero, and county SPM thresholds refuse the column. "
            'Read it as text, for example read_csv(..., dtype={"county_fips": '
            "str})."
        )
    unknown = text - _known_county_fips() if text else text
    if unknown:
        logging.warning(
            f"county_fips holds {len(unknown):,} code(s) that name no county, "
            f"such as {min(unknown)}, so those households use the first "
            "county in their state for county-keyed rules."
        )


def reconcile_geography_with_state(simulation):
    """Make a dataset simulation's geography agree with its ``state_fips``.

    Call this once the dataset has loaded, and before anything is calculated.
    Reconcile each reform arm after its baseline branch has been built.
    """
    if not simulation.is_over_dataset:
        return
    _warn_about_county_codes(simulation)
    states = _stored(simulation, "state_fips")
    if not states:
        return
    unknown = set(np.unique(np.concatenate(list(states.values())))) - set(
        STATE_CODE_BY_FIPS
    )
    if unknown:
        raise ValueError(
            f"state_fips holds code(s) this model has no state for: "
            f"{', '.join(str(code) for code in sorted(unknown))}. It covers the "
            "50 states, DC and Puerto Rico."
        )
    _warn_if_state_changes_between_years(states)

    corrected_labels, conflicting, forgotten = _reconcile(simulation, states)
    baseline = simulation.baseline
    if baseline is not None and baseline is not simulation:
        _reconcile(baseline, _stored(baseline, "state_fips"))

    if corrected_labels:
        logging.warning(
            f"The dataset's {', '.join(sorted(corrected_labels))} disagreed with "
            "state_fips, so state_fips decided each household's state."
        )
    if forgotten:
        households = len(next(iter(states.values())))
        logging.warning(
            f"state_fips puts up to {max(forgotten.values()):,} of {households:,} "
            f"household(s) outside the {', '.join(sorted(conflicting))} read "
            f"for {_span(forgotten)}. That local geography is unknown for those "
            "households. County-keyed rules use the first county in the state "
            "when no county is known. Without a valid county_fips, use "
            'spm={"geography_kind": "national"} for SPM thresholds.'
        )
