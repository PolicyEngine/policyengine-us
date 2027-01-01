from policyengine_us.model_api import *


class takes_up_msp_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Whether an eligible person takes up the Medicare Savings Program"
    definition_period = YEAR
    default_value = True
    documentation = (
        "Discretionary MSP take-up. A false value removes modeled assistance, "
        "except for SSI recipients whose Medicaid enrolls them "
        "(msp_participation). It does not end a Part B buy-in that comes with "
        "Medicaid (medicaid_part_b_buy_in_premium_coverage). Potential benefit "
        "estimates remain available separately."
    )
