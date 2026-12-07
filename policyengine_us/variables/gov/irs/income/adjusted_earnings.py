from policyengine_us.model_api import *


def earnings_before_zero_floor(person, period, parameters, taxable_wages):
    """
    IRC 32(c)(2) earned income before the zero floor: wages measured as
    taxable_wages, disability pay reported as wages, strike benefits and
    self-employment earnings, less the deductible part of self-employment
    tax. States that tax a different wage base, such as California, pass
    their own taxable wages so that a business loss offsets those wages
    before the floor.
    """
    p = parameters(period).gov.irs.ald.misc
    adjustment = (
        (1 - p.self_emp_tax_adj)
        * p.employer_share
        * person("self_employment_tax", period)
    )
    excluded_wages = person("employment_income", period) - taxable_wages
    # "Earned income also includes strike benefits and any disability pay you
    # report as wages", and "Generally, only taxable compensation is
    # included" (Pub. 503 (2025), file page 4). FTB 3506 line 4 lists both
    # for California.
    earnings = add(
        person,
        period,
        ["earned_income", "earned_disability_benefits", "taxable_strike_benefits"],
    )
    return earnings - excluded_wages - adjustment


def medicaid_waiver_payments_left_out_of_earnings(person, period):
    """
    Medicaid waiver payments excluded from gross income that the person
    has not elected to count as earned income for the child and dependent
    care credit (Form 1040 line 1d).
    """
    excluded = person("excluded_medicaid_waiver_payments", period)
    elects = person("elects_medicaid_waiver_payments_in_earned_income", period)
    return excluded * ~elects


class adjusted_earnings(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Personal earned income adjusted for self-employment tax"
    documentation = (
        "Earned income for the IRC 129(b) limit (IRC 129(e)(2), Form 2441 "
        "lines 18-19): W-2 box 1 wages, which leave out pre-tax payroll "
        "deductions and all dependent care benefits, plus disability pay "
        "reported as wages, strike benefits (Pub. 503) and self-employment "
        "earnings less the deductible part of self-employment tax. Taxable "
        "dependent care benefits (Form 1040 line 1e) stay out, though they "
        "count toward earned income under IRC 32(c)(2) and 21(d). It sets each spouse's earned income limit "
        "for the child and dependent care credit and the dependent care "
        "assistance exclusion."
    )
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/32#c_2_A",
        "https://www.law.cornell.edu/uscode/text/26/21#d_1",
        "https://www.law.cornell.edu/cfr/text/26/1.21-2#b_3",
        "https://www.law.cornell.edu/uscode/text/26/129#e_2",
        "https://www.law.cornell.edu/uscode/text/26/402#e_3",
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/p503--2025.pdf#page=4",
        "https://www.irs.gov/instructions/i1040gi",  # Line 1d
    )

    def formula(person, period, parameters):
        # IRC 32(c)(2)(A)(i) counts employee compensation "only if such
        # amounts are includible in gross income", and Treas. Reg.
        # 1.21-2(b)(3) and IRC 129(e)(2) use that definition. Form 2441
        # (lines 4, 5, 18 and 19) starts from Form 1040 line 1z, which
        # leaves out pre-tax payroll deductions such as traditional
        # elective deferrals (IRC 402(e)(3)). Gross earned_income is kept
        # for programs that count wages before these deductions.
        # Form 1040 line 1z holds excluded Medicaid waiver payments only
        # when the person chooses, on line 1d, to count them as earned
        # income for a credit (IRS Notice 2014-7; Schedule 1 line 8s).
        taxable_wages = person(
            "irs_employment_income", period
        ) - medicaid_waiver_payments_left_out_of_earnings(person, period)
        return max_(
            0,
            earnings_before_zero_floor(person, period, parameters, taxable_wages),
        )
