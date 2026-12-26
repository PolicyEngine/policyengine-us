from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.geography.county_helpers import county_str_by_fips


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
    """household_county_str, with UNKNOWN for a household given no county.

    The county formula places a household with no county in its state's
    alphabetically first county. Use this where that county's amounts would
    be a poor guess. A household has a county if its county, its county_str
    or a valid county_fips is an input.
    """
    simulation = household.simulation
    fips = household("county_fips", period).astype(str)
    entered = np.isin(fips, county_str_by_fips().index.to_numpy(dtype=str))
    county_supplied = has_input_for_period(simulation, "county", period)
    if simulation.is_over_dataset:
        holder = simulation.get_holder("county")
        county_supplied |= bool(holder.get_input_periods(simulation.branch_name))
    if county_supplied:
        entered |= household("county", period).decode_to_str() != "UNKNOWN"
    if has_input_for_period(simulation, "county_str", period):
        county = np.asarray(household("county_str", period)).astype(str)
        entered |= (county != "") & (county != "UNKNOWN")
    return where(entered, household_county_str(household, period), "UNKNOWN")


class county_str(Variable):
    value_type = str
    entity = Household
    label = "County (string)"
    documentation = "County variable, stored as a string"
    definition_period = YEAR

    def formula(household, period, parameters):
        return county_name(household, period)
