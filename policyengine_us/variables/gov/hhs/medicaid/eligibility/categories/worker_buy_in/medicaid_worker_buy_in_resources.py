from policyengine_us.model_api import *


class medicaid_worker_buy_in_resources(Variable):
    entity = Person
    value_type = float
    label = "Individual countable resources for Medicaid worker buy-in"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Supply the individual share after authorized resource and work account "
        "exclusions. In Virginia apply ongoing_annual_win_disregard to qualifying savings first. The default covers liquid holdings. The eligibility "
        "formula adds a spouse where the state requires this."
    )
    reference = "https://www.medicaid.gov/medicaid/long-term-services-supports/medicaid-employment-initiatives/ticket-work"

    def formula(person, period, parameters):
        return max_(person("ssi_countable_resources", period.this_year), 0)
