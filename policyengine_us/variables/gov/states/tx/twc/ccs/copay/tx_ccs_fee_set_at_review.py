from policyengine_us.model_api import *


class tx_ccs_fee_set_at_review(Variable):
    value_type = float
    default_value = -1
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    label = "Texas CCS monthly parent fee set at approval or review"
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/40-Tex-Admin-Code-SS-809-19"
    )
    documentation = (
        "Enter the monthly parent share of cost on the Board's notice at initial "
        "approval or the last 12-month review. Enter zero for a zero fee or -1 "
        "if unknown. The latest reported fee applies through the end of the "
        "calendar year. At each new review, and when a child is added to care, "
        "enter the newly set fee from that month on. If last year's fee still "
        "applies in January, enter it again."
    )
