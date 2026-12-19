from policyengine_us.model_api import *


class mt_tanf_qualifying_child_support(Variable):
    value_type = float
    entity = Person
    label = "Verified monthly child support for Montana TANF"
    documentation = (
        "Legally binding support due for dependents outside the household, "
        "verified through regular payments or automatic withholding. Enter "
        "zero when no payment qualifies. If omitted (-1), the model assumes "
        "the annual child support expense recurs evenly over the year."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MT
    default_value = -1
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2",
        "https://dphhs.mt.gov/assets/hcsd/TANF/TANFStatePlan.pdf#page=11",
    )

    def formula(person, period, parameters):
        # Keep an omitted month distinct from both a prior report and zero.
        return -1
