from policyengine_us.model_api import *


class nh_medicaid_ltss_in_and_out_budget_start_offset(Variable):
    value_type = int
    entity = Person
    label = "New Hampshire Medicaid LTSS six-month in-and-out budget start offset"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Number of months (0 to 5) before the determination month that the "
        "elected New Hampshire six-month in-and-out spenddown budget period "
        "began under N.H. Code Admin. R. He-W 878.01."
    )
    reference = "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-W-878.01"

    def formula(person, period, parameters):
        return 0
