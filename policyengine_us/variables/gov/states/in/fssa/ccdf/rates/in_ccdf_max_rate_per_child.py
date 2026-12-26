from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)

provider_region = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates.in_ccdf_rate_region"
).provider_region


class in_ccdf_max_rate_per_child(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Indiana CCDF maximum monthly reimbursement rate per child"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible_child"
    documentation = (
        "Through October 2025, Indiana published one rate sheet per county, "
        "and the model reads the household's. Without a county or county FIPS "
        "input, the county variable gives the state's alphabetically first "
        "county, Adams. An UNKNOWN county reads Marion County's sheet."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/MarionReimbRateCCDF.pdf#page=1",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
        "https://www.in.gov/fssa/carefinder/files/6399-Indiana-3-Region-Classification_v3.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        # Rates follow the provider's county. The model reads the family's.
        # defined_for doesn't stop the lookup from running for households in
        # other states, and the table lists Indiana's 92 counties only.
        county = household_county_str(person.household, period.this_year)
        in_indiana = county_has_state_suffix(county, "IN")
        county = np.where(in_indiana, county, "MARION_COUNTY_IN")
        rate_category = person("in_ccdf_county_rate_category", period)
        age_group = person("in_ccdf_age_group", period)
        weekly_rate = p.full_time[county][rate_category][age_group]
        return monthly_reimbursement(
            person, period, weekly_rate, p.special_needs_multiplier
        )

    def formula_2025_10_05(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        region = provider_region(person, period, parameters)
        provider_type = person("in_ccdf_provider_type", period)
        ptq_level = person("in_ccdf_ptq_level", period)
        age_group = person("in_ccdf_age_group", period)
        full_time_rate = p.full_time_by_region[region][provider_type][ptq_level][
            age_group
        ]
        weekly_rate = full_time_rate * person("in_ccdf_voucher_share", period)
        return monthly_reimbursement(
            person, period, weekly_rate, p.special_needs_multiplier
        )


def monthly_reimbursement(person, period, weekly_rate, special_needs_multiplier):
    monthly_rate = weekly_rate * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    return monthly_rate * where(
        person("is_disabled", period.this_year), special_needs_multiplier, 1
    )
