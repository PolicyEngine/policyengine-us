from policyengine_us.model_api import *


class ak_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        # AS 23.20.350(e) and (f)
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://www.law.cornell.edu/regulations/alaska/8-AAC-85.075",
        "https://labor.alaska.gov/unemployment/calculator/js/benefits-2026.js?q=111326",
    )

    def formula(person, period, parameters):
        weekly = person("ak_ui_weekly_benefit_amount", period)
        allowance = person("ak_ui_dependent_allowance", period)
        weeks = person("ak_ui_max_weeks", period)
        return (weekly + allowance) * weeks
