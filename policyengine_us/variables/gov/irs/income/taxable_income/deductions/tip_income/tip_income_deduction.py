from policyengine_us.model_api import *


REQUIREMENT = "tip_income_deduction_occupation_requirement_met"


def requirement_entered(person, period):
    return has_input_for_period(person.simulation, REQUIREMENT, period)


def own_business_tips(person, period, tips):
    """Tips from the person's own businesses, before their income limit.

    With no reported split, assign as much as possible to wages first.
    """
    reported = person("self_employment_tip_income", period)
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
    relief = person("tip_income_sstb_transition_relief_applies", period)
    if np.any(relief):
        other_wages = max_(
            person("irs_employment_income", period),
            person("payroll_tax_gross_wages", period),
        )
        # IRS or payroll wages alone cannot assign tips to a job beside
        # a loss. Keep the ordinary wage allocation until a split is entered.
        loss = (person("sstb_self_employment_income", period) < 0) | (
            person("self_employment_income", period) < 0
        )
        wages = where(relief & ~loss, max_(wages, other_wages), wages)
    return where(
        reported >= 0,
        min_(reported, tips),
        where(has_business, max_(0, tips - wages), 0),
    )


def tips_outside_excluded_employer(person, period):
    """Return eligible-source tips and their business portion for section 224(c).

    26 U.S.C. 224(d)(2)(B) leaves out an employee's tips if the employer's
    trade is a specified service trade or business. Each spouse has an entry.
    """
    tips = person("tip_income", period)
    business_tips = own_business_tips(person, period, tips)
    # Without the split, the entered amount still shows tips from a business.
    split = person("self_employment_tip_income", period) >= 0
    after_limits = person("reported_qualified_business_tips", period)
    known_business = where(
        split, business_tips, max_(business_tips, min_(after_limits, tips))
    )
    amount = person("sstb_employer_tip_income", period)
    excluded = person("tipped_employer_is_sstb", period)
    claims_relief = (
        requirement_entered(person, period)
        | person("tip_income_sstb_transition_relief_applies", period)
    ) & person(REQUIREMENT, period)
    # Assign tips to wages only once, before removing any employee tips.
    job_tips = max_(0, tips - known_business)
    exclude_all = (amount < 0) & excluded & ~claims_relief
    remaining = where(
        (amount >= 0) & ~claims_relief, tips - min_(amount, job_tips), tips
    )
    return where(exclude_all, known_business, remaining), where(
        exclude_all, known_business, business_tips
    )


def self_employment_tip_amounts(person, period, tips, business_tips):
    """Return total tips after the business limit and the business part."""
    # Keep profits separate so a loss cannot use up another business's tips.
    schedule_c = person("self_employment_income", period)
    sstb = person("sstb_self_employment_income", period)
    farm = person("farm_operations_income", period)
    partnership = person("partnership_income", period)
    s_corp = person("s_corp_income", period)
    combined = person("partnership_s_corp_income", period)
    earnings = person("partnership_self_employment_net_earnings", period)
    # Net profit is the Schedule E amount (Form 1040 instructions, page 104).
    # Candidate: us:qualified-tips-partner-statement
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
    # Section 224(c) tests each business alone, but these inputs don't say which
    # business paid the tips, so several businesses share one limit.
    after_limits = person("reported_qualified_business_tips", period)
    reported = person("self_employment_tip_income", period)
    # A partnership's statement cannot support a partner's deduction under
    # section 224(a). With only an S corporation loss and evidence of a
    # partnership, keep the ordinary limit even if a positive amount was entered.
    partnership_only = (
        (s_corp < 0) & ((earnings > 0) | (combined > s_corp)) & (profit == 0)
    )
    # Even without a split, a reported zero settles the limit when the
    # source rule already assigns every tip to the person's business.
    business_zero = (
        (reported < 0)
        & (after_limits == 0)
        & (person("employment_income", period) == 0)
        & (business_tips > 0)
        & (business_tips == tips)
    )
    after_limits = where(partnership_only, 0, after_limits)
    net_income = where(
        ((after_limits >= 0) & (reported >= 0)) | business_zero,
        after_limits,
        max_(0, profit - deductions),
    )

    limited_tips = tips - max_(0, business_tips - net_income)
    # When a job may have paid the rest, keep those tips in the total.
    counted = min_(business_tips, net_income)
    # Without a split, an explicit after-limit amount also identifies
    # business tips that wages alone would hide.
    counted = where(reported >= 0, counted, max_(counted, min_(after_limits, tips)))
    return max_(limited_tips, min_(after_limits, tips)), max_(0, counted)


def limit_self_employment_tips(person, period, tips, business_tips):
    return self_employment_tip_amounts(person, period, tips, business_tips)[0]


def qualified_tips(person, period, parameters):
    """Tips in a listed occupation, before the business income limit.

    26 U.S.C. 224(d)(2)(B) looks at the business in which a person receives the
    tips. Profit from the person's own specified service business therefore
    does not identify the employer. Use the occupation group for job tips
    only when the employer and occupation requirement are unknown.
    """
    tips, _ = tips_outside_excluded_employer(person, period)
    return qualified_tips_from_sources(person, period, parameters, tips)


def qualified_tips_from_sources(person, period, parameters, tips):
    reported = person("self_employment_tip_income", period)
    after_limits = person("reported_qualified_business_tips", period)
    employee_tips = where(reported >= 0, max_(0, tips - reported), 0)
    other_business_tips = min_(tips - employee_tips, max_(0, after_limits))
    # Candidate: us:qualified-tips-employer
    # Notice 2025-69 offers broader relief. An explicit true selects it.
    code = person("treasury_tipped_occupation_code", period)
    p = parameters(period).gov.irs.deductions.tip_income
    listed = np.isin(code, p.listed_occupation_codes)
    groups = p.employee_occupation_groups
    # On a joint return, one filer's exclusion identifies the other job
    # as allowed. A dependent's entry cannot identify either employer.
    filer = ~person("is_tax_unit_dependent", period)
    excluded = person("tipped_employer_is_sstb", period)
    status = person.tax_unit("filing_status", period)
    spouse_confirms = (
        (status == status.possible_values.JOINT)
        & filer
        & ~excluded
        & person.tax_unit.any(filer & excluded)
    )
    amount_entered = person("sstb_employer_tip_income", period) >= 0
    employee_tips = employee_tips * (
        amount_entered | spouse_confirms | np.isin(code, groups)
    )
    only_own_business_is_sstb = (
        listed
        & (person("sstb_self_employment_income", period) > 0)
        & ~person("business_is_sstb", period)
        & (not requirement_entered(person, period))
    )
    return where(
        # Preserve an entered eligibility decision without a code, but
        # an affirmative entry cannot put an unlisted code on Treasury's list.
        person(REQUIREMENT, period) & ((code == 0) | listed),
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
    tip_income, business_tips = tips_outside_excluded_employer(person, period)
    filing_status = tax_unit("filing_status", period)
    p = parameters(period).gov.irs.deductions.tip_income
    start = p.phase_out.start[filing_status]
    magi_excess = max_(magi - start, 0)
    # 26 U.S.C. 224(b)(2)(A): $100 for each $1,000 of excess. Schedule
    # 1-A, line 11, drops any fraction of a $1,000 increment.
    increments = np.floor(magi_excess / p.phase_out.increment)
    phase_out_amount = increments * p.phase_out.increment * p.phase_out.rate
    limited_tips = limit_self_employment_tips(person, period, tip_income, business_tips)
    if p.sstb_transition_relief and has_input_for_period(
        person.simulation, "tip_income_after_sstb_net_income_limit", period
    ):
        supplied = person("tip_income_after_sstb_net_income_limit", period)
        limited_tips = where(supplied >= 0, min_(limited_tips, supplied), limited_tips)
    qualified_tip_income = min_(
        limited_tips,
        qualified_tips_from_sources(person, period, parameters, tip_income),
    )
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
