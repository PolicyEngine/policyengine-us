from policyengine_us.model_api import *


class pa_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
    )

    def formula(person, period, parameters):
        return person("pa_ui_weekly_benefit_amount", period) * person(
            "pa_ui_max_weeks", period
        )
