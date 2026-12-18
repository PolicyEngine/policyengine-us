from policyengine_us.model_api import *


class al_ssp_needs_based_income(Variable):
    value_type = float
    entity = Person
    label = "Alabama SSP monthly unearned income based on need"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-3-Public-Assistance-Payment-Manual.pdf#page=8"
    documentation = (
        "The portion of SSI unearned income consisting of needs-based payments, "
        "including any needs-based VA pension entered under veterans_benefits. "
        "Exclude VA disability compensation from this input."
    )

    def formula(person, period):
        return person("financial_assistance", period)
