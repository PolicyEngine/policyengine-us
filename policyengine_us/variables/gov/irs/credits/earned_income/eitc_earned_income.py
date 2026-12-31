from policyengine_us.model_api import *


def earned_income_before_medicaid_waiver_exclusion(tax_unit, period):
    """
    IRC 32(c)(2) earned income of the filers, less the deductible part of
    self-employment tax, before removing excluded Medicaid waiver payments
    and before the zero floor. The EITC and the additional child tax credit
    each remove the payments a filer does not elect to include.
    """
    # IRC 32(c)(2)(A)(i) includes employee compensation only when
    # includible in gross income. The EIC worksheet starts from Form
    # 1040 line 1z (including W-2 box 1), already reduced by qualifying
    # payroll deductions. Reuse federal taxable wages without another
    # deduction, so supplied W-2 wages are not reduced twice.
    earned_income_sources = [
        "irs_employment_income",
        # Dependent care benefits above the IRC 129 exclusion (Form 1040
        # line 1e) are includible in gross income, so they are earned
        # income under IRC 32(c)(2)(A)(i).
        "taxable_dependent_care_benefits",
        "self_employment_income",
        "sstb_self_employment_income",
        "farm_operations_income",
        "partnership_self_employment_net_earnings",
        # Taxable disability pensions before minimum retirement age
        # (Form 1040 line 1h; Pub. 596).
        "earned_disability_benefits",
        # Taxable strike and lockout benefits, also Form 1040 line 1h:
        # "If strike and lockout benefits are taxable, the benefits are
        # generally earned income" (Pub. 596 (2025)). Pub. 596 (2010)
        # called strike benefits a union pays its members earned income.
        "taxable_strike_benefits",
    ]
    gross_earned_income = sum(
        tax_unit_non_dep_sum(source, tax_unit, period)
        for source in earned_income_sources
    )
    self_employment_tax_ald = tax_unit_non_dep_sum(
        "self_employment_tax_ald_person", tax_unit, period
    )
    return gross_earned_income - self_employment_tax_ald


class eitc_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Earned income for the EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-2",
        "https://uscode.house.gov/us/usc/t26/s402/#e-3",
        "https://uscode.house.gov/us/usc/t26/s125/#a",
        "https://uscode.house.gov/us/usc/t26/s106/#d",
        "https://www.irs.gov/publications/p596",
        "https://www.irs.gov/instructions/i1040gi",
        # Strike and lockout benefits as earned income.
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=8",
        "https://www.irs.gov/pub/irs-prior/p596--2010.pdf#page=12",
        # Excluded Medicaid waiver payments the filer elects to include.
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
    )

    def formula(tax_unit, period, parameters):
        earned_income = earned_income_before_medicaid_waiver_exclusion(tax_unit, period)
        # IRC 32(c)(2)(B)(iv), effective under Pub. L. 103-465 §723(b).
        # Keep this out of the calculation shared with the refundable CTC.
        if period.start.year >= 1994:
            earned_income = earned_income - tax_unit_non_dep_sum(
                "inmate_pay", tax_unit, period
            )
        # Medicaid waiver payments excluded under IRS Notice 2014-7 stay in
        # employment income; EIC worksheet line 2 removes them unless the
        # person elects to include all of them (IRS Q&A 9).
        excluded = tax_unit_non_dep_sum(
            "eitc_excluded_medicaid_waiver_payments", tax_unit, period
        )
        return max_(0, earned_income - excluded)
