from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.geography.county_helpers import (
    county_str_by_fips,
    readable_text,
)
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
    fips = readable_text(household("county_fips", period))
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


def latest_county_fips(household, year):
    """Each household's county_fips from the latest year it was entered for.

    Core carries a code to later years, until any household enters one for the
    later year. The others are then blank, so read their earlier entry here.
    """
    simulation = household.simulation
    holder = simulation.get_holder("county_fips")
    fips = readable_text(household("county_fips", year))
    entered_periods = holder.get_input_periods(simulation.branch_name)
    earlier = [known for known in entered_periods if known.start < year.start]
    for known in sorted(earlier, key=lambda known: known.start, reverse=True):
        entry = readable_text(household("county_fips", known))
        fips = where(fips == "", entry, fips)
    return fips


def entered_county_str(household, period):
    """The county entered for each household, or UNKNOWN if none was.

    The county formula places a household with no county in its state's
    alphabetically first county. Use this where that county's amounts would
    be a poor guess. A county_str outranks a county, and a county outranks a
    county_fips. An entry that isn't a county in the household's state is
    passed over for the next one. As in the county formula, a name counts for
    the year it was entered for, and Core carries a county_fips to later years
    but not to earlier ones.
    """
    year = period.this_year
    simulation = household.simulation
    state = np.asarray(household("state_code", year).decode_to_str()).astype(str)
    state_suffix = np.char.add("_", state)

    def prefer(name, fallback):
        return where(np.char.endswith(name, state_suffix), name, fallback)

    fips = latest_county_fips(household, year)
    from_fips = county_str_by_fips().reindex(fips).fillna("UNKNOWN")
    entered = prefer(from_fips.to_numpy(dtype=str), "UNKNOWN")

    # Calculate both names even if nobody entered one. Core then records that
    # this result depends on them, and drops it when a branch adds a county.
    county = np.asarray(household("county", year).decode_to_str()).astype(str)
    names = np.asarray(household("county_str", year))

    county_supplied = has_input_for_period(simulation, "county", year)
    if simulation.is_over_dataset:
        holder = simulation.get_holder("county")
        county_supplied |= bool(holder.get_input_periods(simulation.branch_name))
    if county_supplied:
        entered = prefer(county, entered)

    if has_input_for_period(simulation, "county_str", year):
        known = [
            name if name in County.__members__ else "UNKNOWN"
            for name in readable_text(names)
        ]
        entered = prefer(np.array(known, dtype=str), entered)
    return entered


class county_str(Variable):
    value_type = str
    entity = Household
    label = "County (string)"
    documentation = "County variable, stored as a string"
    definition_period = YEAR

    def formula(household, period, parameters):
        return county_name(household, period)
