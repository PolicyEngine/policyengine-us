from policyengine_us.model_api import *


class wy_power_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-1100-extended-menu/",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=25",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        is_child = person("is_child", year)
        # A co-resident adult relative represents the student's caretaker.
        lives_with_caretaker = person.family.any(~is_child)
        exclude_earnings = (
            is_child
            & person("is_tax_unit_dependent", year)
            & person("is_full_time_student", year)
            & ~person("is_parent", year)
            & lives_with_caretaker
        )
        earnings = person("tanf_gross_earned_income", period)
        gross_earned = spm_unit.sum(where(exclude_earnings, 0, earnings))
        disregard = spm_unit("wy_power_earned_income_disregard", period)
        return max_(gross_earned - disregard, 0)
