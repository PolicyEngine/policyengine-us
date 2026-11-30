from policyengine_us.model_api import *


def limit_self_employment_tips(person, period, tip_income):
    self_employment_income = person("self_employment_income", period)
    sstb_income = person("sstb_self_employment_income", period)
    business_profit = self_employment_income + sstb_income
    is_self_employed = person("is_self_employed", period) | (business_profit != 0)
    # Aggregate inputs show which business earned the tips only when the person
    # has no wages and one kind of business income. Partnership and S
    # corporation income are checked one by one, so a gain and a loss cannot
    # cancel, and together, for a supplied total.
    other_sources = [
        "employment_income",
        "farm_operations_income",
        "partnership_income",
        "s_corp_income",
        "partnership_s_corp_income",
        "partnership_self_employment_net_earnings",
    ]
    has_other_source = np.any(
        [person(source, period) != 0 for source in other_sources], axis=0
    )
    has_two_kinds = (self_employment_income != 0) & (sstb_income != 0)
    has_single_business = is_self_employed & ~has_other_source & ~has_two_kinds
    allocable_deductions = add(
        person,
        period,
        [
            "self_employment_tax_ald_person",
            "self_employed_pension_contribution_ald_person",
            "self_employed_health_insurance_ald_person",
        ],
    )
    # Section 224(c): each business's tips can count up to its net income.
    net_income = max_(0, business_profit - allocable_deductions)
    single_business_excess = where(
        has_single_business, max_(0, tip_income - net_income), 0
    )
    reported_excess = person("tip_income_deduction_excess_business_tips", period)
    excess_tips = where(reported_excess >= 0, reported_excess, single_business_excess)
    return tip_income - min_(max_(0, tip_income), excess_tips)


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
    limited_tip_income = limit_self_employment_tips(person, period, tip_income)
    qualified_tip_income = limited_tip_income * occupation_requirement_met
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
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=100",
        "https://www.irs.gov/pub/irs-pdf/f1040s1a.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        if not parameters(period).gov.irs.deductions.tip_income.in_effect:
            return 0
        # Section 224(b)(2)(B) adds back income excluded under sections 911, 931 and 933.
        magi = tax_unit("agi_plus_section_911_931_933_exclusions", period)
        return compute_tip_income_deduction(tax_unit, period, parameters, magi)
