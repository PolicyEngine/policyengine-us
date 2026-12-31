from importlib import import_module

from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix
from policyengine_us.variables.household.expense.childcare.childcare_provider_county import (
    childcare_county_str,
)

provider_region = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates.in_ccdf_rate_region"
).provider_region
child_rate_category = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates.in_ccdf_county_rate_category"
).child_rate_category
child_age_group = import_module(
    "policyengine_us.variables.gov.states.in.fssa.ccdf.rates.in_ccdf_age_group"
).child_age_group


class in_ccdf_max_rate_per_child(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Indiana CCDF maximum monthly reimbursement rate per child"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible_child"
    documentation = (
        "Through October 4, 2025, Indiana published one rate sheet per county. "
        "The model reads the provider's county, or the family's if the provider's "
        "isn't entered. With neither, or an UNKNOWN county, it reads Marion "
        "County's sheet. October 2025 weighs that sheet and the schedule by "
        "county group by days, 4 and 27."
    )
    reference = (
        "https://www.in.gov/fssa/carefinder/files/MarionReimbRateCCDF.pdf#page=1",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=41",
        "https://www.in.gov/fssa/carefinder/files/6399-Indiana-3-Region-Classification_v3.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        # defined_for doesn't stop the lookup from running for households in
        # other states, and the table lists Indiana's 92 counties only.
        county = childcare_county_str(person, period)
        in_indiana = county_has_state_suffix(county, "IN")
        county = np.where(in_indiana, county, "MARION_COUNTY_IN")
        rate_category = child_rate_category(person, period)
        age_group = child_age_group(person, period, parameters)
        weekly_rate = p.full_time[county][rate_category][age_group]
        if str(period) == "2025-10":
            # The schedule by county group began on the fifth.
            new_rate = weekly_rate_by_region(person, period, parameters)
            weekly_rate = (weekly_rate * 4 + new_rate * 27) / 31
        return monthly_reimbursement(
            person, period, weekly_rate, p.special_needs_multiplier
        )

    def formula_2025_10_05(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        weekly_rate = weekly_rate_by_region(person, period, parameters)
        return monthly_reimbursement(
            person, period, weekly_rate, p.special_needs_multiplier
        )


def weekly_rate_by_region(person, period, parameters):
    effective = max(str(period.start), "2025-10-05")
    p = parameters(effective).gov.states["in"].fssa.ccdf.rates
    region = provider_region(person, period, parameters)
    provider_type = person("in_ccdf_provider_type", period)
    ptq_level = person("in_ccdf_ptq_level", period)
    age_group = child_age_group(person, period, parameters)
    return p.full_time_by_region[region][provider_type][ptq_level][age_group]


def monthly_reimbursement(person, period, weekly_rate, special_needs_multiplier):
    monthly_rate = weekly_rate * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    return monthly_rate * where(
        person("is_disabled", period.this_year), special_needs_multiplier, 1
    )
