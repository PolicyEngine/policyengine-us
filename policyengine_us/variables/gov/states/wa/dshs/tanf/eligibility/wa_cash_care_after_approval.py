from policyengine_us.model_api import *


class wa_cash_care_after_approval(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "All dependent care costs this month came after Washington cash aid approval"
    )
    documentation = (
        "Enter true for each month in which all reported care costs came after "
        "approval of TANF, SFA or RCA. None of those costs reduces earnings. "
        "False or omitted leaves the timing unknown unless TANF enrollment "
        "or an approval month earlier in the year already establishes it."
    )
    definition_period = MONTH
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170"
