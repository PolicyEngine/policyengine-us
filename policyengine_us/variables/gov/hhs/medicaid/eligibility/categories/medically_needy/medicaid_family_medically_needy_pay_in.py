from policyengine_us.model_api import *


class medicaid_family_medically_needy_pay_in(Variable):
    entity = Person
    value_type = float
    label = "Payment credited by the state toward the current family spenddown"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Report amounts accepted and allocated by the agency, net of refunds. "
        "Do not count the same bill or payment twice. For New York use the "
        "district payment inputs."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        return 0
