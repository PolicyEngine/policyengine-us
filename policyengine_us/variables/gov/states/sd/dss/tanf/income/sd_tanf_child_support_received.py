from policyengine_us.model_api import *


class sd_tanf_child_support_received(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Child support received by the South Dakota TANF assistance unit"
    documentation = (
        "Report child support available to the assistance unit in the month "
        "received, including payments passed through by the Office of Child "
        "Support Enforcement. Enter it for the child or for somebody else in the "
        "child's SPM unit. An amount entered for somebody in another SPM unit, such "
        "as a grandmother with a unit of her own, doesn't count for the child."
    )
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A02.html"

    def formula(person, period, parameters):
        # Use zero for a month with no reported amount.
        return 0
