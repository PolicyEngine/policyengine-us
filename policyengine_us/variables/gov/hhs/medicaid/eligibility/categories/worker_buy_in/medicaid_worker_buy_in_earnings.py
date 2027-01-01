from policyengine_us.model_api import *


class medicaid_worker_buy_in_earnings(Variable):
    value_type = float
    entity = Person
    label = "Monthly earnings for a Medicaid buy-in for workers with disabilities"
    unit = USD
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/cfr/text/20/416.1110"

    def formula(person, period, parameters):
        sources = [
            "ssi_earned_income",
            "farm_operations_income",
            "partnership_self_employment_net_earnings",
        ]
        return max_(add(person, period, sources), 0)
