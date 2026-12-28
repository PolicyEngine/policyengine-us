from policyengine_us.model_api import *


class nd_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "North Dakota UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = ("https://ndlegis.gov/cencode/t52c06.pdf#page=9",)

    def formula(person, period, parameters):
        return person("nd_ui_weekly_benefit_amount", period) * person(
            "nd_ui_max_weeks", period
        )
