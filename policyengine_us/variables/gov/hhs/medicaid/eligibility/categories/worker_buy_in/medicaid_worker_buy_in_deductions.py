from policyengine_us.model_api import *


class medicaid_worker_buy_in_deductions(Variable):
    entity = Person
    value_type = float
    label = "Additional state-authorized Medicaid worker deductions"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Allowable deductions after ordinary SSI adjustments. Do not include "
        "work expenses or other amounts already deducted in the budget."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return 0
