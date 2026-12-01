from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tip_income.reported_qualified_tips import (
    qualified_tips_for_deduction,
)


def apply_tip_deduction_limits(qualified_tips, magi, start, p):
    magi_excess = max_(magi - start, 0)
    # 26 U.S.C. 224(b)(2)(A): $100 for each $1,000 of excess. Schedule
    # 1-A, line 11, drops any fraction of a $1,000 increment.
    increments = np.floor(magi_excess / p.phase_out.increment)
    phase_out_amount = increments * p.phase_out.increment * p.phase_out.rate
    return max_(0, min_(p.cap, qualified_tips) - phase_out_amount)


def compute_tip_income_deduction(tax_unit, period, parameters, magi):
    """Compute the qualified tips deduction using the supplied modified AGI."""
    # Section 224 applies to taxable years beginning after December 31,
    # 2024, and 224(h) allows no deduction for any taxable year beginning
    # after December 31, 2028.
    if not parameters(period).gov.irs.deductions.tip_income.in_effect:
        return 0
    person = tax_unit.members
    qualified_tips = qualified_tips_for_deduction(person, period)
    filing_status = tax_unit("filing_status", period)
    p = parameters(period).gov.irs.deductions.tip_income
    # 26 U.S.C. 224(e)(1): only tips received by a filer with a valid SSN
    # count. Dependents' tips belong on their own returns.
    eligible_person = person("tip_income_deduction_eligible_person", period)
    total_tip_income = tax_unit.sum(qualified_tips * eligible_person)
    deduction = apply_tip_deduction_limits(
        total_tip_income, magi, p.phase_out.start[filing_status], p
    )
    # 26 U.S.C. 224(f): a married individual takes the deduction only on
    # a joint return. Spouses considered unmarried under section 7703(b)
    # file as head of household and keep it.
    separate = filing_status == filing_status.possible_values.SEPARATE
    ssn_requirement_met = tax_unit("tip_income_deduction_ssn_requirement_met", period)
    return where(ssn_requirement_met & ~separate, deduction, 0)


class tip_income_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Tip income deduction"
    unit = USD
    definition_period = YEAR
    defined_for = "tip_income_deduction_ssn_requirement_met"
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        "https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.tip_income.in_effect:
            return 0
        # Section 224(b)(2)(B) adds back income excluded under sections 911, 931 and 933.
        magi = tax_unit("agi_plus_section_911_931_933_exclusions", period)
        return compute_tip_income_deduction(tax_unit, period, parameters, magi)
