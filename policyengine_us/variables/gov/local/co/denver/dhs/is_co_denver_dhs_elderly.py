from policyengine_us.model_api import *


class is_co_denver_dhs_elderly(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    documentation = "Is elderly per Denver DHS guidelines"
    label = "Denver DHS elderly"

    def formula(person, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs
        return person("age", period) >= p.elderly_age_threshold

    def formula_2025(person, period, parameters):
        p = parameters(period).gov.local.co.denver.dhs
        threshold = p.elderly_age_threshold
        annual_age = person("age", period)
        elderly_all_year = np.ones(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            monthly_age = person("monthly_age", month)
            reported = person("medicaid_ltss_monthly_age_explicit_marker", month)
            age_this_month = where(
                (monthly_age == 0) & ~reported, annual_age, monthly_age
            )
            elderly_all_year = elderly_all_year & (age_this_month >= threshold)
        return elderly_all_year
