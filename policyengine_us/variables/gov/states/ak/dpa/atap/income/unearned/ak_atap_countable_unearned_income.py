from policyengine_us.model_api import *


class ak_atap_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alaska ATAP countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.470&secEnd=7.45.470",
        "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.400&secEnd=7.45.400",
    )
    defined_for = StateCode.AK

    def formula(spm_unit, period, parameters):
        # Per 7 AAC 45.400, recipients must surrender child support payments
        # to Child Support Services Agency but may retain up to $50 monthly.
        p = parameters(period).gov.states.ak.dpa.atap.income
        person = spm_unit.members
        outside = person("ak_atap_outside_grown_child", period)
        gross_unearned = spm_unit.sum(
            where(outside, 0, person("tanf_gross_unearned_income", period))
        )
        child_support = spm_unit.sum(
            where(outside, 0, person("child_support_received", period))
        )
        # Exclude up to $50 of child support (deduction)
        child_support_exclusion = min_(child_support, p.deductions.child_support)
        return gross_unearned - child_support_exclusion
