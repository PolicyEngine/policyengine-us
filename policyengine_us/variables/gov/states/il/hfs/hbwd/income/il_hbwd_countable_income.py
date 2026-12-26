from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.aabd.income.earned.il_aabd_earned_income_after_exemption_person import (
    earnings_after_schedule,
)


class il_hbwd_countable_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Illinois Health Benefits for Workers with Disabilities countable income"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.335",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
    )
    defined_for = "is_tax_unit_head_or_spouse"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        earned = person("il_hbwd_countable_earned_income", period)
        unearned = person("il_hbwd_countable_unearned_income", period)
        p = parameters(period).gov.states.il.dhs.aabd.income.exemption
        remaining, _ = earnings_after_schedule(person, period, False, p)
        worker = (person("is_disabled", period) | person("is_blind", period)) & (
            person("il_hbwd_gross_earned_income", period) > 0
        )
        unused = where(worker, max_(p.flat - remaining, 0), 0)
        # Section 120.335(a)(1) excludes support from the disregard.
        # Keep gross receipts for premiums under 120.510(n)(1).
        support = max_(person("alimony_income", period), 0)
        deduction = min_(unused, max_(unearned - support, 0))
        return spm_unit.sum(earned + unearned - deduction)
