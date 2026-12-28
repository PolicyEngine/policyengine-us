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
        "Support Enforcement. Enter it on the child it is for or on someone "
        "in the same SPM unit. Only that unit counts the payment."
    )
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A02.html"

    def formula(person, period, parameters):
        # Use zero for a month with no reported amount.
        return 0
