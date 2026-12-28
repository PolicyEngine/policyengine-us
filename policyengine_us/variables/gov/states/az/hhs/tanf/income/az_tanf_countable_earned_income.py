from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.tanf.eligibility.az_tanf_income_eligible import (
    gross_cents,
)


class az_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arizona TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractional dollars until the final grant is floored.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        # Sum person-level earned income after $90 flat and 30% disregards
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        earned = person("az_tanf_earned_income_after_disregard_person", period)
        # Recompute only amounts subject to whole-dollar issuance from cents.
        floor_grant = spm_unit.any(children) | (
            spm_unit("az_tanf_immigration_excluded_members", period) > 0
        )
        if np.any(floor_grant):
            p = parameters(period).gov.states.az.hhs.tanf.income.deductions
            gross = gross_cents(person, period, parameters, "earned") / (
                100 * MONTHS_IN_YEAR
            )
            precise = max_(gross - p.flat, 0) * (1 - p.percentage)
            earned = where(spm_unit.project(floor_grant), precise, earned)
        after_disregards = where(
            spm_unit.any(children),
            spm_unit.sum(earned * children),
            spm_unit.sum(earned),
        )
        # Subtract dependent care deduction
        care_deduction = spm_unit("az_tanf_dependent_care_deduction", period)
        return max_(after_disregards - care_deduction, 0)
