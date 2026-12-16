from policyengine_us.model_api import *


class medicaid_worker_buy_in_initial_month(Variable):
    entity = Person
    value_type = bool
    label = "Initial worker buy-in enrollment month"
    definition_period = MONTH
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return False
