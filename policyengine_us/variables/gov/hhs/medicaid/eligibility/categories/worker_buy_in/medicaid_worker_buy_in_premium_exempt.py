from policyengine_us.model_api import *


class medicaid_worker_buy_in_premium_exempt(Variable):
    entity = Person
    value_type = bool
    label = "Worker has a verified exemption from the monthly Medicaid buy-in charge"
    definition_period = MONTH
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return False
