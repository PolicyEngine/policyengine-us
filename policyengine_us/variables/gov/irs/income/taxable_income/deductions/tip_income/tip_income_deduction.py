from policyengine_us.model_api import *


def limit_self_employment_tips(person, period, tips):
    # Keep profits separate so a loss cannot use up another business's tips.
    schedule_c = person("self_employment_income", period)
    sstb = person("sstb_self_employment_income", period)
    farm = person("farm_operations_income", period)
    partnership = person("partnership_income", period)
    s_corp = person("s_corp_income", period)
    combined = person("partnership_s_corp_income", period)
    earnings = person("partnership_self_employment_net_earnings", period)
    # The combined amount and K-1 earnings can describe the same income.
    # Prefer separate amounts, then the total, then earnings alone.
    pass_through = where(
        (partnership != 0) | (s_corp != 0),
        max_(0, partnership) + max_(0, s_corp),
        max_(0, where(combined != 0, combined, earnings)),
    )
    profit = max_(0, schedule_c) + max_(0, sstb) + max_(0, farm) + pass_through
    deductions = add(
        person,
        period,
        [
            "self_employment_tax_ald_person",
            "self_employed_health_insurance_ald_person",
            "self_employed_pension_contribution_ald_person",
        ],
    )
    net_income = max_(0, profit - deductions)

    # With no reported split, assign as much as possible to wages first.
    has_business = person("is_self_employed", period) | np.any(
        [
            amount != 0
            for amount in (
                schedule_c,
                sstb,
                farm,
                partnership,
                s_corp,
                combined,
                earnings,
            )
        ],
        axis=0,
    )
    wages = max_(0, person("employment_income", period))
    reported = person("self_employment_tip_income", period)
    business_tips = where(
        reported >= 0,
        min_(reported, tips),
        where(has_business, max_(0, tips - wages), 0),
    )
    return tips - max_(0, business_tips - net_income)


def compute_tip_income_deduction(tax_unit, period, parameters, magi):
    """Compute the qualified tips deduction using the supplied modified AGI."""
    # Section 224 applies to taxable years beginning after December 31,
    # 2024, and 224(h) allows no deduction for any taxable year beginning
    # after December 31, 2028.
    if not parameters(period).gov.irs.deductions.tip_income.in_effect:
        return 0
    person = tax_unit.members
    tip_income = person("tip_income", period)
    occupation_requirement_met = person(
        "tip_income_deduction_occupation_requirement_met", period
    )
    filing_status = tax_unit("filing_status", period)
    p = parameters(period).gov.irs.deductions.tip_income
    start = p.phase_out.start[filing_status]
    magi_excess = max_(magi - start, 0)
    # 26 U.S.C. 224(b)(2)(A): $100 for each $1,000 of excess. Schedule
    # 1-A, line 11, drops any fraction of a $1,000 increment.
    increments = np.floor(magi_excess / p.phase_out.increment)
    phase_out_amount = increments * p.phase_out.increment * p.phase_out.rate
    limited_tips = limit_self_employment_tips(person, period, tip_income)
    qualified_tip_income = limited_tips * occupation_requirement_met
    # 26 U.S.C. 224(e)(1): only tips received by a filer with a valid SSN
    # count. Dependents' tips belong on their own returns.
    eligible_person = person("tip_income_deduction_eligible_person", period)
    total_tip_income = tax_unit.sum(qualified_tip_income * eligible_person)
    capped_tip_income = min_(p.cap, total_tip_income)
    deduction = max_(0, capped_tip_income - phase_out_amount)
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
        "https://www.law.cornell.edu/uscode/text/26/224",
        "https://www.law.cornell.edu/uscode/text/26/224#c",
        "https://www.ecfr.gov/current/title-26/section-1.224-1#p-1.224-1(e)",
        "https://www.irs.gov/pub/irs-prior/f1040s1a--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.tip_income.in_effect:
            return 0
        # Section 224(b)(2)(B) adds back income excluded under sections 911, 931 and 933.
        magi = tax_unit("agi_plus_section_911_931_933_exclusions", period)
        return compute_tip_income_deduction(tax_unit, period, parameters, magi)
