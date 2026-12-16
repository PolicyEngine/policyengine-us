from policyengine_us.model_api import *


class medicaid_worker_buy_in_continuing(Variable):
    entity = Person
    value_type = bool
    label = "Worker continuing Medicaid buy-in from the preceding month"
    definition_period = MONTH
    documentation = (
        "Report actual prior participation when renewal income or resource rules apply."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"
