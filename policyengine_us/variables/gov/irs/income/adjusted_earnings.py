from policyengine_us.model_api import *


def earnings_before_se_tax_deduction(person, period):
    """Gross wages and other earned income, net of business expenses."""
    # "Earned income also includes strike benefits and any disability pay you
    # report as wages", and "Generally, only taxable compensation is
    # included" (Pub. 503 (2025), file page 4). FTB 3506 line 4 lists both
    # for California.
    return add(
        person,
        period,
        ["earned_income", "earned_disability_benefits", "taxable_strike_benefits"],
    )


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
    earnings = earnings_before_se_tax_deduction(person, period)
    return earnings - excluded_wages - adjustment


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
        "https://uscode.house.gov/us/usc/t26/s32/#c-2-A",
        "https://uscode.house.gov/us/usc/t26/s21/#d-1",
        "https://www.ecfr.gov/current/title-26/section-1.21-2#p-1.21-2(b)(3)",
        "https://uscode.house.gov/us/usc/t26/s129/#e-2",
        "https://uscode.house.gov/us/usc/t26/s402/#e-3",
        "https://www.irs.gov/pub/irs-prior/i2441--2025.pdf#page=4",
        "https://www.irs.gov/pub/irs-prior/p503--2025.pdf#page=4",
        "https://www.irs.gov/instructions/i1040gi",  # Line 1d
        # Line 1d: payments go there "if you choose to include nontaxable
        # payments in earned income for purposes of claiming a credit".
        "https://www.irs.gov/pub/irs-prior/i1040gi--2024.pdf#page=24",
        # Lines 4 and 5: earned income starts from Form 1040 line 1z.
        "https://www.irs.gov/pub/irs-prior/i2441--2024.pdf#page=4",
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
        # income "for purposes of claiming a credit" (IRS Notice 2014-7;
        # Schedule 1 line 8s). Either the EITC or the additional child tax
        # credit election puts them there, and Form 2441 lines 4 and 5 start
        # from line 1z without taking them back out.
        excluded = person("excluded_medicaid_waiver_payments", period)
        elects_eitc = person("elects_medicaid_waiver_payments_in_earned_income", period)
        elects_actc = person(
            "elects_medicaid_waiver_payments_in_actc_earned_income", period
        )
        on_line_1z = elects_eitc | elects_actc
        taxable_wages = person("irs_employment_income", period) - excluded * ~on_line_1z
        return max_(
            0,
            earnings_before_zero_floor(person, period, parameters, taxable_wages),
        )
