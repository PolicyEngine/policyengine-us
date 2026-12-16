from policyengine_us.model_api import *


class medicaid_worker_buy_in_health_premiums(Variable):
    entity = Person
    value_type = float
    label = "Applicable health premiums deducted from the state buy-in charge"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report only insurance costs allowed by the state after excluding any "
        "amounts already used in the income calculation."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return 0
