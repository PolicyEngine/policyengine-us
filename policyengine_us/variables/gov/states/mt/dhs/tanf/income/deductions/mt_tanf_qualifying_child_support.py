from policyengine_us.model_api import *


class mt_tanf_qualifying_child_support(Variable):
    value_type = float
    entity = Person
    label = "Qualifying monthly child support deduction for Montana TANF"
    documentation = (
        "Monthly qualifying child support deducted from Montana TANF countable "
        "income. Uses mt_tanf_verified_child_support when verified for the "
        "month (positive amount or mt_tanf_has_verified_child_support=true), "
        "otherwise falls back to annual child_support_expense divided by 12."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MT
    default_value = 0
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/tanf602-1jan012018.pdf#page=2",
        "https://dphhs.mt.gov/assets/hcsd/TANF/TANFStatePlan.pdf#page=11",
    )

    def formula(person, period, parameters):
        verified = person("mt_tanf_verified_child_support", period)
        has_verified = person("mt_tanf_has_verified_child_support", period) | (
            verified > 0
        )
        annual_support = max_(person("child_support_expense", period.this_year), 0)
        return where(
            has_verified,
            max_(verified, 0),
            annual_support / MONTHS_IN_YEAR,
        )
