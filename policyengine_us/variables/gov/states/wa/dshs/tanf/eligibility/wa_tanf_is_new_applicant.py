from policyengine_us.model_api import *


class wa_tanf_is_new_applicant(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Applies for Washington TANF or SFA and doesn't get it yet"
    documentation = (
        "Child support that the family receives before approval is its income. "
        "From approval on, the support goes to the state. With this entry, support "
        "entered for a child counts in full against the child's payment standard. "
        "Without it, the deduction for somebody on SSI comes off that support too. "
        "Leave out support that the state keeps."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-422-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0162",
    )
