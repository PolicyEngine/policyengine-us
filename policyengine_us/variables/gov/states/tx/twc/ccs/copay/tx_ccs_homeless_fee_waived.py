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
        "homelessness until the fee is reinstated (40 TAC section 809.52), in a "
        "12-month period that was determined with a zero fee before October 1, "
        "2026, under another exemption in 40 TAC section 809.19(a)(3) such as "
        "SNAP E&T child care, and in months without care. The model spreads the "
        "year's bill over twelve months and charges a fee in every month that "
        "isn't entered as true. If all of "
        "the year's care falls into free months, enter true for the whole year. "
        "Before 2027 is_homeless decides."
    )
