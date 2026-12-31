from policyengine_us.model_api import *


class mt_tanf_qualifying_quarters(Variable):
    value_type = int
    entity = Person
    label = "Verified qualifying quarters of work for Montana TANF"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    default_value = 40
    documentation = (
        "Enter the applicant's verified total. Include work by living or "
        "deceased natural, adoptive or stepparents before the applicant "
        "turned 18, including before birth. Include a spouse's work during "
        "marriage if still married or the spouse has died. "
        "Exclude quarters after 1996 in which the applicant or credited worker "
        "received federal means-tested benefits such as Medicaid, TANF or SSI. "
        "Food, heating, child care and housing assistance do not disqualify a quarter. "
        "If omitted, the model assumes 40 quarters."
    )
    # PDF pages 9-10
    reference = "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF301.2.pdf#page=9"
