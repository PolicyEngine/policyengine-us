from policyengine_us.model_api import *


class wa_cash_assistance_care_work_hours(Variable):
    value_type = float
    entity = SPMUnit
    label = "Work hours for the Washington cash assistance care deduction"
    definition_period = MONTH
    unit = "hour"
    default_value = -1
    reference = (
        "https://app.leg.wa.gov/WAC/default.aspx?cite=388-450-0170&pdf=true#page=1"
    )
    documentation = (
        "Hours worked in the benefit month that apply to the dependent care "
        "deduction. Supply the hours used for the cash assistance unit's case. "
        "A negative or missing value leaves the deduction at zero."
    )
