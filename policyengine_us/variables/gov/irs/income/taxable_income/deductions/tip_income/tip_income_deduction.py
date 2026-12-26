from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_earned_incomes,
    form_7206_plan_index,
)
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
    share,
)


def business_net_income(person, period):
    """Add up each kind of business's profit after its own deductions.

    Section 224(c) tests each business alone, so a loss or a deduction in one
    business doesn't reduce another's net income.
    """
    schedule_c = max_(0, person("self_employment_income", period)) + max_(
        0, person("sstb_self_employment_income", period)
    )
    farm = max_(0, person("farm_operations_income", period))
    earnings = max_(0, person("partnership_self_employment_net_earnings", period))
    partnership = person("partnership_income", period)
    s_corp = person("s_corp_income", period)
    total = person("partnership_s_corp_income", period)
    # Net profit is the Schedule E amount (Form 1040 instructions, page 104). The
    # total less the reported part gives the other part. K-1 earnings can exceed
    # the partnership's income, because they leave out a limited partner's share
    # of a loss (26 U.S.C. 1402(a)(13)). They only stand in when no Schedule E
    # amount covers the partnership. A total of zero counts as not entered: once
    # one person enters a total, everyone else's reads zero (policyengine-core#810).
    # Candidate: us:qualified-tips-partner-statement
    from_total = where(s_corp != 0, total - s_corp, min_(total, earnings))
    partnership = select(
        [partnership != 0, (total == 0) | (total == s_corp)],
        [partnership, earnings],
        default=from_total,
    )
    s_corp = where((s_corp != 0) | (total == 0), s_corp, total - partnership)

    # Split the self-employment tax deduction by profit (Form 7206 lines 5-7).
    # The health plan belongs to one business, and the model bases retirement
    # contributions on Schedule C income. The QBI deduction uses the same split.
    tax = person("self_employment_tax_ald_person", period)
    taxed_profit = schedule_c + farm + earnings
    pension = person("self_employed_pension_contribution_ald_person", period)
    health = person("self_employed_health_insurance_ald_person", period)
    plan = form_7206_plan_index(
        person, period, form_7206_earned_incomes(person, period)
    )
    return (
        max_(
            0,
            schedule_c
            - tax * share(schedule_c, taxed_profit)
            - pension
            - health * (plan == 0),
        )
        + max_(0, farm - tax * share(farm, taxed_profit) - health * (plan == 1))
        + max_(
            0,
            partnership - tax * share(earnings, taxed_profit) - health * (plan == 2),
        )
        + max_(0, s_corp - health * (plan == 3))
    )


def limit_self_employment_tips(person, period, tips):
    net_income = business_net_income(person, period)

    # With no reported split, assign as much as possible to wages first.
    has_business = person("is_self_employed", period) | np.any(
        [
            person(source, period) != 0
            for source in (
                "self_employment_income",
                "sstb_self_employment_income",
                "farm_operations_income",
                "partnership_income",
                "s_corp_income",
                "partnership_s_corp_income",
                "partnership_self_employment_net_earnings",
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


def qualified_tips(person, period):
    """Tips in a listed occupation, before the business income limit.

    26 U.S.C. 224(d)(2)(B) looks at the business in which a person receives the
    tips. Profit from the person's own specified service business therefore
    doesn't rule out tips reported as an employee's.
    """
    tips = person("tip_income", period)
    reported = person("self_employment_tip_income", period)
    employee_tips = where(reported >= 0, max_(0, tips - reported), 0)
    only_own_business_is_sstb = (
        (person("treasury_tipped_occupation_code", period) > 0)
        & (person("sstb_self_employment_income", period) > 0)
        & ~person("business_is_sstb", period)
    )
    return where(
        person("tip_income_deduction_occupation_requirement_met", period),
        tips,
        employee_tips * only_own_business_is_sstb,
    )


def compute_tip_income_deduction(tax_unit, period, parameters, magi):
    """Compute the qualified tips deduction using the supplied modified AGI."""
    # Section 224 applies to taxable years beginning after December 31,
    # 2024, and 224(h) allows no deduction for any taxable year beginning
    # after December 31, 2028.
    if not parameters(period).gov.irs.deductions.tip_income.in_effect:
        return 0
    person = tax_unit.members
    tip_income = person("tip_income", period)
    filing_status = tax_unit("filing_status", period)
    p = parameters(period).gov.irs.deductions.tip_income
    start = p.phase_out.start[filing_status]
    magi_excess = max_(magi - start, 0)
    # 26 U.S.C. 224(b)(2)(A): $100 for each $1,000 of excess. Schedule
    # 1-A, line 11, drops any fraction of a $1,000 increment.
    increments = np.floor(magi_excess / p.phase_out.increment)
    phase_out_amount = increments * p.phase_out.increment * p.phase_out.rate
    limited_tips = limit_self_employment_tips(person, period, tip_income)
    qualified_tip_income = min_(limited_tips, qualified_tips(person, period))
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
        "https://www.law.cornell.edu/uscode/text/26/224#d_2_B",
        "https://www.law.cornell.edu/uscode/text/26/1402#a_13",
        "https://www.ecfr.gov/current/title-26/section-1.224-1#p-1.224-1(e)",
        "https://www.irs.gov/pub/irs-prior/f1040s1a--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=104",
        # Form 7206 lines 5-7: each business's share of self-employment tax.
        "https://www.irs.gov/pub/irs-prior/f7206--2023.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.tip_income.in_effect:
            return 0
        # Section 224(b)(2)(B) adds back income excluded under sections 911, 931 and 933.
        magi = tax_unit("agi_plus_section_911_931_933_exclusions", period)
        return compute_tip_income_deduction(tax_unit, period, parameters, magi)
