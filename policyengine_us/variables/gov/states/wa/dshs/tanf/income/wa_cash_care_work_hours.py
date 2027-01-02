from policyengine_us.model_api import *


class wa_cash_care_work_hours(Variable):
    value_type = int
    entity = SPMUnit
    label = "Hours worked in the Washington cash assistance approval month"
    documentation = (
        "Enter the monthly hours worked that apply to the dependent care "
        "deduction. Zero is in the first bracket. Minus one means unknown."
    )
    default_value = -1
    definition_period = MONTH
    # An entry counts in its own month only.
    calculate_output = calculate_output_add
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0170"
