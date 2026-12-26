from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_earned_incomes,
    form_7206_plan_index,
)


def business_net_income(person, period):
    """The most that a person's business tips can count for.

    Section 224(c) tests each business alone. The income inputs don't say which
    business paid the tips, so several businesses share one limit: all profits
    less all deductions. reported_qualified_business_tips replaces it.
    """
    own_businesses = [
        person(source, period)
        for source in (
            "self_employment_income",
            "sstb_self_employment_income",
            "farm_operations_income",
        )
    ]
    has_own_business = np.any([income != 0 for income in own_businesses], axis=0)
    partnership = person("partnership_income", period)
    s_corp = person("s_corp_income", period)
    total = person("partnership_s_corp_income", period)
    earnings = person("partnership_self_employment_net_earnings", period)

    # Net profit is the Schedule E amount (Form 1040 instructions, page 104). An
    # entered total less the reported part gives the other part. K-1 earnings can
    # exceed the partnership's income, because they leave out a limited partner's
    # share of a loss (26 U.S.C. 1402(a)(13)), so they only stand in when no total
    # was entered. A total of zero counts as not entered: once one person enters a
    # total, everyone else's reads zero (policyengine-core#810).
    # Candidate: us:qualified-tips-partner-statement
    total_entered = (total != 0) & has_input_for_period(
        person.simulation, "partnership_s_corp_income", period
    )
    # The other part counts even though the reported part may have paid the tips.
    # That is too much, for example, for tips from an S corporation with a loss
    # next to K-1 earnings. reported_qualified_business_tips tells them apart.
    other_part = select(
        [total_entered, (partnership == 0) & (s_corp < 0)],
        [total - partnership - s_corp, earnings],
        default=0,
    )
    one_part = (partnership != 0) != (s_corp != 0)
    pass_through = where(
        (partnership != 0) | (s_corp != 0),
        max_(0, partnership)
        + max_(0, s_corp)
        # A person's own business may have paid the tips instead.
        + max_(0, other_part) * (one_part & ~has_own_business),
        max_(0, where(total != 0, total, earnings)),
    )
    profit = sum(max_(0, income) for income in own_businesses) + pass_through

    # A shareholder's health plan is measured against the wages that the S
    # corporation pays (Form 7206 line 11). If the corporation reports no profit
    # or loss, the plan doesn't lower the limit of a person's only business.
    plan = form_7206_plan_index(
        person, period, form_7206_earned_incomes(person, period)
    )
    businesses = sum(income != 0 for income in own_businesses) + (
        (partnership != 0) | (earnings != 0)
    )
    s_corp_has_no_income = (s_corp == 0) & ((total == 0) | (total == partnership))
    plan_elsewhere = (plan == 3) & s_corp_has_no_income & (businesses == 1)
    deductions = (
        person("self_employment_tax_ald_person", period)
        + person("self_employed_pension_contribution_ald_person", period)
        + person("self_employed_health_insurance_ald_person", period) * ~plan_elsewhere
    )
    return max_(0, profit - deductions)


def limit_self_employment_tips(person, period, tips):
    after_limits = person("reported_qualified_business_tips", period)
    net_income = where(
        after_limits >= 0, after_limits, business_net_income(person, period)
    )

    # With no reported split, assign as much as possible to wages first.
    has_business = (after_limits >= 0) | person("is_self_employed", period)
    has_business |= np.any(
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
    doesn't rule out tips reported as an employee's, or as qualified tips of the
    person's other businesses. An entered occupation requirement replaces this.
    """
    requirement = "tip_income_deduction_occupation_requirement_met"
    tips = person("tip_income", period)
    reported = person("self_employment_tip_income", period)
    after_limits = person("reported_qualified_business_tips", period)
    employee_tips = where(reported >= 0, max_(0, tips - reported), 0)
    other_business_tips = min_(tips - employee_tips, max_(0, after_limits))
    only_own_business_is_sstb = (
        (person("treasury_tipped_occupation_code", period) > 0)
        & (person("sstb_self_employment_income", period) > 0)
        & ~person("business_is_sstb", period)
        & (not has_input_for_period(person.simulation, requirement, period))
    )
    return where(
        person(requirement, period),
        tips,
        (employee_tips + other_business_tips) * only_own_business_is_sstb,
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
        # Form 7206 line 11: an S corporation's plan is measured against its wages.
        "https://www.irs.gov/pub/irs-prior/f7206--2023.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.tip_income.in_effect:
            return 0
        # Section 224(b)(2)(B) adds back income excluded under sections 911, 931 and 933.
        magi = tax_unit("agi_plus_section_911_931_933_exclusions", period)
        return compute_tip_income_deduction(tax_unit, period, parameters, magi)
