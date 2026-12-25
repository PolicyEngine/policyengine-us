from policyengine_us.model_api import *


class sd_tanf_non_trust_interest(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "South Dakota TANF interest from sources other than a trust"
    documentation = (
        "The portion of reported interest income attributable to non-trust "
        "sources for the month."
    )
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html"

    def formula(person, period, parameters):
        # Use zero for a month with no reported amount.
        return 0
