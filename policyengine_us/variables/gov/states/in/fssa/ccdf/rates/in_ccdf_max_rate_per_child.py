from policyengine_us.model_api import *


class in_ccdf_max_rate_per_child(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Indiana CCDF maximum monthly reimbursement rate per child"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible_child"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=37",
        "https://www.in.gov/fssa/carefinder/files/6399-Indiana-3-Region-Classification_v3.pdf#page=1",
    )
    documentation = (
        "The household county proxies for the provider's county. An unknown "
        "county uses the mixed-region schedule. The county variable defaults "
        "Indiana households without county information to Adams County, which "
        "also uses the mixed-region schedule. Monthly periods use the schedule "
        "in effect on the first day of the month."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        return monthly_reimbursement(
            person, period, p.full_time, p.special_needs_multiplier
        )

    def formula_2025_10_05(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        county = person.household("county_str", period.this_year)
        region = select(
            [
                np.isin(county, p.rate_region.urban),
                np.isin(county, p.rate_region.rural),
            ],
            ["URBAN", "RURAL"],
            default="MIXED",
        )
        return monthly_reimbursement(
            person, period, p.full_time_october_2025[region], p.special_needs_multiplier
        )


def monthly_reimbursement(person, period, rates, special_needs_multiplier):
    provider_type = person("in_ccdf_provider_type", period)
    ptq_level = person("in_ccdf_ptq_level", period)
    age_group = person("in_ccdf_age_group", period)
    weekly_rate = rates[provider_type][ptq_level][age_group]
    monthly_rate = weekly_rate * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
    return monthly_rate * where(
        person("is_disabled", period.this_year), special_needs_multiplier, 1
    )
