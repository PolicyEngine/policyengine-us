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
        exclude_earnings = person("wy_power_student_earnings_exempt", period)
        earnings = person("tanf_gross_earned_income", period)
        included = where(exclude_earnings, 0, earnings)
        disregard = spm_unit("wy_power_earned_income_disregard", period)
        # DFS §906.B.1 caps each eligible worker's deduction at their wages.
        # Only a qualifying couple can pool the allowance (§906.B.2).
        eligible = person("wy_power_individual_disregard_eligible", period)
        individual = where(
            eligible,
            min_(
                max_(included, 0),
                person.spm_unit("wy_power_earned_income_disregard", period),
            ),
            0,
        )
        couple = spm_unit("wy_power_has_qualifying_married_couple", period)
        deduction = where(couple, disregard, spm_unit.sum(individual))
        return max_(spm_unit.sum(included) - deduction, 0)
