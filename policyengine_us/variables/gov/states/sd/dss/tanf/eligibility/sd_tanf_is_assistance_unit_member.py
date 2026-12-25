from policyengine_us.model_api import *


class sd_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Member of the South Dakota TANF assistance unit"
    documentation = (
        "Report actual assistance-unit membership for the payment month. "
        "The child support deduction uses this input to identify eligible payers."
    )
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A04.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
    )

    def formula(person, period, parameters):
        return False
