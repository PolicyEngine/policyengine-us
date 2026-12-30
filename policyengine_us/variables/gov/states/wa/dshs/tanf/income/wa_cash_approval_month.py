from policyengine_us.model_api import *


class wa_cash_approval_month(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Washington cash assistance approval for a full month"
    documentation = (
        "Enter true only in the month TANF, SFA or RCA was approved, "
        "when eligibility began on the first day. Enter verified costs "
        "for each dependent and the hours worked in that month."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170"
