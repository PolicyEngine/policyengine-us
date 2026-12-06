from policyengine_us.model_api import *


class nh_medicaid_ltss_monthly_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire Medicaid LTSS monthly nursing facility Medicaid rate"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Optional monthly Medicaid nursing facility payment rate preserved "
        "until redetermination under N.H. Code Admin. R. He-W 858.05(c)(2) "
        "and He-W 876.01(f). Distinct from month-specific incurred facility "
        "care expenses in medicaid_ltss_cost_of_care, which never carry "
        "across months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-W-858.05",
        "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-W-876.01",
    )
