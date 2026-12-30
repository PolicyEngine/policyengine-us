from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.geography.county_helpers import county_str_by_fips
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)

NEW_YORK_CITY = [
    "BRONX_COUNTY_NY",
    "KINGS_COUNTY_NY",
    "NEW_YORK_COUNTY_NY",
    "QUEENS_COUNTY_NY",
    "RICHMOND_COUNTY_NY",
]


def entered_county_outside_nyc(household, year):
    """Which homes entered a New York county outside the city, and its name.

    Without an entry the model fills in the state's first county, Albany,
    so the name alone doesn't show where a home is.
    """
    simulation = household.simulation

    def entered(name, blanks):
        value = np.asarray(household(name, year))
        if name == "county":
            value = household(name, year).decode_to_str()
        if simulation.is_over_dataset:
            # A data file's county holds for every year.
            periods = simulation.get_holder(name).get_input_periods(
                simulation.branch_name
            )
            supplied = bool(periods)
        else:
            supplied = has_input_for_period(simulation, name, year)
        return supplied & ~np.isin(value.astype(str), blanks)

    county = np.asarray(household_county_str(household, year)).astype(str)
    named = entered("county", ["UNKNOWN"]) | entered("county_str", ["", "UNKNOWN"])
    # A code counts only if it is the code of the county that the model uses.
    fips = np.asarray(household("county_fips", year)).astype(str)
    from_fips = county_str_by_fips().reindex(fips).fillna("UNKNOWN")
    coded = entered("county_fips", [""]) & (from_fips.to_numpy(dtype=str) == county)
    outside = np.char.endswith(county, "_COUNTY_NY") & ~np.isin(county, NEW_YORK_CITY)
    return (named | coded) & outside, county


def housing_cost(spm_unit, period):
    # Pre-subsidy rent avoids a cycle through housing assistance and TANF.
    pre_subsidy_rent = add(spm_unit, period, ["pre_subsidy_rent"])
    other_housing = add(
        spm_unit,
        period,
        [
            "real_estate_taxes",
            "homeowners_association_fees",
            "mortgage_payments",
            "homeowners_insurance",
        ],
    )
    return pre_subsidy_rent + other_housing


class ny_tanf_shelter_allowance(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York TANF shelter allowance"
    documentation = (
        "From July 2016, households that enter their county use its shelter "
        "maximum, capped at New York City's maximum for one person. "
        "All other households use New York City's maximum."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.3"

    def formula(spm_unit, period, parameters):
        # Per 18 NYCRR 352.3(a): shelter allowance equals actual rental
        # obligation up to the local agency maximum schedule.
        p = parameters(period).gov.states.ny.otda.tanf.need_standard.shelter
        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_table_size)
        shelter_max = p.maximum[capped_size]

        return min_(housing_cost(spm_unit, period), shelter_max)

    def formula_2016_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ny.otda.tanf.need_standard.shelter
        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_table_size)
        outside, county = entered_county_outside_nyc(
            spm_unit.household, period.this_year
        )
        # Any county of the table does for the homes that keep the city's schedule.
        safe_county = where(outside, county, "ALBANY_COUNTY_NY")
        city_max = p.maximum[capped_size]
        county_max = p.maximum_outside_new_york_city[safe_county][capped_size]
        # A woman who is pregnant with her first child may belong in the lower
        # schedule for families without children, so one person never gets more here.
        county_max = where(size == 1, min_(county_max, city_max), county_max)
        shelter_max = where(outside, county_max, city_max)
        return min_(housing_cost(spm_unit, period), shelter_max)
