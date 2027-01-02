from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wy.dfs.power.income.wy_power_student_earnings_exempt import (
    secondary_pupil,
)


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
        # Section 507 leaves SSI recipients and their wages out of the unit.
        exclude_earnings = person("wy_power_student_earnings_exempt", period) | ~person(
            "wy_power_unit_member", period
        )
        earnings = person("tanf_gross_earned_income", period)
        included = where(exclude_earnings, 0, earnings)
        disregard = spm_unit("wy_power_earned_income_disregard", period)
        # DFS §906.B.1 caps each eligible worker's deduction at their wages.
        # Spouses pool the allowance under W.S. 42-2-103(e)(iv).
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
        wages = spm_unit.sum(included)
        workers = spm_unit.sum(individual)
        # DFS §1101.F applies one allowance to parent and child wages together.
        age = person("age_in_month", period)
        child = (age < 18) | ((age == 18) & secondary_pupil(person, period))
        shared_wages = spm_unit.sum(where(eligible | child, included, 0))
        shared = where(spm_unit.any(eligible), min_(disregard, shared_wages), 0)
        deduction = where(couple, disregard, max_(workers, shared))
        return max_(wages - deduction, 0)
