from policyengine_us.model_api import *


class tx_ccs_homeless_fee_waived(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Texas CCS charges no parent fee in this month over homelessness"
    defined_for = StateCode.TX
    reference = "https://www.sos.texas.gov/sites/default/files/register/issue-5304515f-2026-09-18/pdf/0918/0918adop.pdf#page=45"
    documentation = (
        "Read from January 2027. Enter true for every month in which the family "
        "owes no fee: in the first 90 days of care for a child experiencing "
        "homelessness until the parent meets the work requirement and the fee is "
        "reinstated (40 TAC section 809.52(c)(3)), in a 12-month period that was "
        "determined with a zero fee before October 1, 2026, and under another "
        "exemption in 40 TAC section 809.19(a)(3) such as SNAP E&T child care. "
        "Enter months without care as false in tx_ccs_care_in_month: they owe no "
        "fee, and the year's bill counts only in the other months. Without that "
        "entry the model spreads the bill over twelve months, so months without "
        "care need true here. Every month with care that isn't entered as true "
        "follows the ordinary fee rules, with the fee set at the last review as "
        "its ceiling. Before 2027 is_homeless decides."
    )
