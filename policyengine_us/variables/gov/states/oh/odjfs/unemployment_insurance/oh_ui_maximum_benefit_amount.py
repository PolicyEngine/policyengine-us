from policyengine_us.model_api import *


class oh_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Ohio UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "oh_ui_monetarily_eligible"
    reference = "https://codes.ohio.gov/ohio-revised-code/section-4141.30"

    def formula(person, period, parameters):
        weekly_benefit = person("oh_ui_weekly_benefit_amount", period)
        max_weeks = person("oh_ui_max_weeks", period)
        return weekly_benefit * max_weeks
