from policyengine_us.model_api import *


class wv_works_earned_income_exempt(Variable):
    value_type = bool
    entity = Person
    label = "West Virginia WORKS minor whose earnings are exempt"
    definition_period = MONTH
    reference = (
        "https://code.wvlegislature.gov/9-9-3/",
        "https://bfa.wv.gov/media/40020/download?inline#page=583",
    )
    defined_for = StateCode.WV

    def formula_1999_06_11(person, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.works.income
        is_minor = person("monthly_age", period) < p.earned_income_exemption_age_limit
        is_dependent = person("is_tax_unit_dependent", period.this_year)
        is_parent = person("is_parent", period.this_year)
        in_secondary_school = person("is_in_secondary_school", period.this_year)
        return is_minor & (is_dependent | (is_parent & in_secondary_school))
