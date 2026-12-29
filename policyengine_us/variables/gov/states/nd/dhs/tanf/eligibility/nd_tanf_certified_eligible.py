from policyengine_us.model_api import *


class nd_tanf_certified_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Family has documented North Dakota TANF eligibility"
    definition_period = MONTH
    # Head Start counts certified months, including months before December.
    quantity_type = FLOW
    set_input = set_input_dispatch_by_period
    calculate_output = calculate_output_add
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_105_35.htm"
    documentation = (
        "Report eligibility certified by the state for the month, including "
        "eligible months with no cash payment."
    )
