from policyengine_us.model_api import *


class mt_tanf_has_verified_child_support(Variable):
    value_type = bool
    entity = Person
    label = "Has verified monthly child support report for Montana TANF"
    documentation = (
        "Set to true for a month in which verified qualifying child support "
        "is explicitly reported (including $0 when a prior obligation ended), "
        "overriding the recurring annual child_support_expense fallback."
    )
    definition_period = MONTH
    defined_for = StateCode.MT
    default_value = False
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2",
        "https://dphhs.mt.gov/assets/hcsd/TANF/TANFStatePlan.pdf#page=11",
    )

    def formula(person, period):
        # Prevent prior-month flags from carrying forward to unreported months.
        return person.filled_array(False)
