from policyengine_us.model_api import *


class oh_pipp_plus_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Enrolled in Ohio's Percentage of Income Payment Plan Plus"
    defined_for = StateCode.OH
    default_value = False
    reference = (
        "https://liheapch.acf.gov/docs/2027/state-plans/OH_Plan_2027.pdf#page=10",
        "https://wofb.org/wp-content/uploads/2025/01/ATTACHMENT-2025-5-HEAP-FAQ-for-Customers.pdf#page=1",
    )
