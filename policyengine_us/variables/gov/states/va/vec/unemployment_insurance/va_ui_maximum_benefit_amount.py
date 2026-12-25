from policyengine_us.model_api import *


class va_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Virginia UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "va_ui_monetarily_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-607/",
    )

    def formula_2026(person, period, parameters):
        weekly_amount = person("va_ui_weekly_benefit_amount", period)
        max_weeks = person("va_ui_max_weeks", period)
        return weekly_amount * max_weeks
