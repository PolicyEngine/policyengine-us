from policyengine_us.model_api import *


class nm_medicaid_worker_quarter_earnings(Variable):
    entity = Person
    value_type = float
    label = "New Mexico qualifying worker earnings for the quarter"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Supply documented quarter earnings if they differ from three months at "
        "the current rate."
    )
    reference = (
        "https://www.srca.nm.gov/wp-content/uploads/attachments/08.243.0500.pdf#page=2"
    )
    defined_for = StateCode.NM

    def formula(person, period, parameters):
        return person("medicaid_worker_buy_in_earnings", period) * 3
