from policyengine_us.model_api import *


class sd_tanf_child_support_paid(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Legally mandated child support paid to another household"
    documentation = (
        "Report payments in the month paid for children in another household "
        "under a court order, administrative order, or other legally enforceable "
        "separation agreement."
    )
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A04.html"

    def formula(person, period, parameters):
        # Use zero for a month with no reported amount.
        return 0
