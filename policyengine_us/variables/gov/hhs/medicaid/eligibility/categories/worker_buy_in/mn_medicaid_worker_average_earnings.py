from policyengine_us.model_api import *


class mn_medicaid_worker_average_earnings(Variable):
    entity = Person
    value_type = float
    label = "Minnesota gross monthly earnings averaged over the review period"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Enter the agency average when income varies across the review period. "
        "Annual earnings default to an even monthly pattern."
    )
    reference = "https://www.revisor.mn.gov/statutes/2026/cite/256B.057"
    defined_for = StateCode.MN

    def formula(person, period, parameters):
        return person("medicaid_worker_buy_in_earnings", period)
