from policyengine_us.model_api import *


class mt_tanf_verified_child_support(Variable):
    value_type = float
    entity = Person
    label = "Verified monthly child support paid for Montana TANF"
    documentation = (
        "Legally binding monthly child support paid for dependents outside the "
        "household, verified through regular payments or automatic withholding. "
        "Nonzero values override the annual child_support_expense fallback; "
        "pair with mt_tanf_has_verified_child_support=true to override with $0."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MT
    default_value = 0
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2",
        "https://dphhs.mt.gov/assets/hcsd/TANF/TANFStatePlan.pdf#page=11",
    )

    def formula(person, period):
        # Prevent prior-month reports from carrying forward to unreported months.
        return person.filled_array(0)
