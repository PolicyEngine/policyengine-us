from policyengine_us.model_api import *


class pa_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Pennsylvania UI maximum weeks"
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance.duration
        return min_(person("pa_ui_credit_weeks", period), p.max_weeks)
