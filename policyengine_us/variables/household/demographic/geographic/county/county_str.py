from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_str_by_fips
from policyengine_us.variables.household.demographic.geographic.county.county_enum import (
    County,
)


def county_name(household, period):
    """Each household's county name, as the county_str formula gives it."""
    county = household("county", period).decode_to_str()
    if household.simulation.is_over_dataset:
        return county
    # When some households supply a county, Core gives the others UNKNOWN
    # and skips the county formula, which is what reads FIPS codes. Read
    # the code here for a household that has one.
    unknown = county == "UNKNOWN"
    if not unknown.any():
        return county
    fips = household("county_fips", period).astype(str)
    from_fips = county_str_by_fips().reindex(fips).fillna("UNKNOWN")
    from_fips = from_fips.to_numpy(dtype=str)
    # Core carries a code to later years, so a household that has moved can
    # still have one from its old state.
    state = household("state_code", period).decode_to_str().astype(str)
    in_state = np.char.endswith(from_fips, np.char.add("_", state))
    return where(unknown & in_state, from_fips, county)


def household_county_str(household, period):
    """county_str, filled in for households that Core leaves blank.

    When some households supply county_str, Core gives the others a blank
    and skips the formula. Give those households their own county name if
    it is in their state. A county from another state, such as one from a
    FIPS code kept from before a move, leaves the blank, which takes the
    state's default rating area.
    """
    county = household("county_str", period)
    blank = county == ""
    if not blank.any():
        return county
    name = np.asarray(county_name(household, period)).astype(str)
    state = household("state_code", period).decode_to_str().astype(str)
    in_state = np.char.endswith(name, np.char.add("_", state))
    return where(blank & in_state, name, county)


def entered_county_str(household, period):
    """The county entered for each household, or UNKNOWN if none was.

    The county formula places a household with no county in its state's
    alphabetically first county. Use this where that county's amounts would
    be a poor guess. An entry for an earlier year counts until a later one, so
    a family that moves can give the new county in another form. Within a year,
    a county_str outranks a county, and a county outranks a county_fips. An
    entry that isn't a county in the household's state is passed over.
    """
    year = period.this_year
    simulation = household.simulation
    state = np.asarray(household("state_code", year).decode_to_str()).astype(str)
    state_suffix = np.char.add("_", state)

    # Calculate both names even if nobody entered one. Core then records that
    # this result depends on them, and drops it when a branch adds a county.
    household("county", year)
    household("county_str", year)

    entries = []
    for rank, name in enumerate(["county_fips", "county", "county_str"]):
        entered_for = simulation.get_holder(name).get_input_periods(
            simulation.branch_name
        )
        if not simulation.is_over_dataset:
            entries += [
                (when.start, rank, name, when)
                for when in entered_for
                if when.start <= year.start
            ]
        # A dataset's counties hold for every year, and Core carries them over,
        # except for county_str.
        elif year in entered_for or (entered_for and name != "county_str"):
            entries.append((year.start, rank, name, year))

    entered = np.full(household.count, "UNKNOWN", dtype=object)
    for _, _, name, when in sorted(entries, key=lambda entry: entry[:2]):
        names = entry_names(household, name, when)
        entered = np.where(np.char.endswith(names, state_suffix), names, entered)
    return entered.astype(str)


def entry_names(household, name, period):
    """County names for the entries in county_fips, county or county_str."""
    values = household(name, period)
    if name == "county":
        return np.asarray(values.decode_to_str()).astype(str)
    if name == "county_fips":
        names = county_str_by_fips().reindex(values.astype(str)).fillna("UNKNOWN")
        return names.to_numpy(dtype=str)
    # Core can store text as UTF-8 bytes, which numpy reads as ASCII.
    names = [
        value.decode("utf-8") if isinstance(value, bytes) else str(value)
        for value in np.asarray(values)
    ]
    known = [value if value in County.__members__ else "UNKNOWN" for value in names]
    return np.array(known, dtype=str)


class county_str(Variable):
    value_type = str
    entity = Household
    label = "County (string)"
    documentation = "County variable, stored as a string"
    definition_period = YEAR

    def formula(household, period, parameters):
        return county_name(household, period)
