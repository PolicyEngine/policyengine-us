from policyengine_us.model_api import *


class nd_ccap_new_eligibility_period(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.ND
    label = "North Dakota CCAP eligibility period starts this month"
    documentation = (
        "Report a new period at redetermination when CCAP enrollment continues "
        "without a break. A gap in recorded enrollment also ends carryover."
    )
    reference = "https://www.nd.gov/dhs/policymanuals/40028/Content/400_28_45_05.htm"
