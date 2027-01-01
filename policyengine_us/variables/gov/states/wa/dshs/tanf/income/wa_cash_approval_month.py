from policyengine_us.model_api import *


class wa_cash_approval_month(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington cash assistance approval for a full month"
    documentation = (
        "Enter true only in the month TANF, SFA or RCA was approved, "
        "when eligibility began on the first day. Enter verified costs "
        "for each dependent and the hours worked in that month. Care in "
        "later months of the year then counts as after approval, unless "
        "verified care can't come off (see wa_cash_verified_care)."
    )
    definition_period = MONTH
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170"
