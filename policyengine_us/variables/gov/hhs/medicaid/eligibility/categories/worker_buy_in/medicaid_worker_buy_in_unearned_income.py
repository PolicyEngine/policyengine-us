from policyengine_us.model_api import *


class medicaid_worker_buy_in_unearned_income(Variable):
    entity = Person
    value_type = float
    label = "Monthly unearned income considered for Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report the state amount before the general exclusion. Unspecified "
        "months use annual SSI-source income divided by twelve."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return max_(person("ssi_unearned_income", period), 0)
