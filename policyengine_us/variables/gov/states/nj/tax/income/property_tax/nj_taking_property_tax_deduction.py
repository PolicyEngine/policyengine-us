from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income._nj_income_tax_from_schedules import (
    nj_income_tax_from_schedules,
)
from policyengine_us.variables.gov.states.nj.tax.income.credits.cdcc.nj_cdcc import (
    _full_year_eligible,
    _matched_credit,
    _qualifying_individuals,
)


class nj_taking_property_tax_deduction(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Household taking New Jersey property tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF pages 2, 4.
        "https://pub.njleg.gov/bills/9697/PL96/60_.PDF#page=2",
        "https://pub.njleg.state.nj.us/Bills/2018/PL18/45_.HTM",
        "https://pub.njleg.gov/Bills/2022/AL23/72_.PDF#page=1",
        "https://pub.njleg.gov/bills/2020/PL21/308_.PDF#page=1",
        # PDF pages 31, 45-46.
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=31",
    )
    defined_for = "nj_property_tax_deduction_eligible"

    # P.L.2018, c.45, sections 5 and 12: no care credit before 2018,
    # nonrefundable in 2018-2020. P.L.2021, c.308 made it refundable from 2021.
    def formula(tax_unit, period, parameters):
        _, _, tax_before, tax_after, credit = _property_tax_options(
            tax_unit, period, parameters
        )
        return np.round(tax_before - tax_after, 2) >= credit

    def formula_2018(tax_unit, period, parameters):
        # The filer may elect either (P.L. 1996, c. 60, section 6(a)). This takes
        # the lower tax after the care credit. Worksheet H compares before it.
        income_before, income_after, tax_before, tax_after, credit = (
            _property_tax_options(tax_unit, period, parameters)
        )
        p = parameters(period).gov.states.nj.tax.income.credits.cdcc
        maximum = p.max_amount.calc(
            _qualifying_individuals(tax_unit, period, parameters)
        )
        cdcc_before = _matched_credit(tax_unit, period, p.rate, income_before, maximum)
        cdcc_after = _matched_credit(tax_unit, period, p.rate, income_after, maximum)
        owed_before = tax_before - min_(cdcc_before, tax_before)
        owed_after = tax_after - min_(cdcc_after, tax_after)
        return np.round(owed_before - owed_after, 2) >= credit

    def formula_2021(tax_unit, period, parameters):
        (
            taxable_income_before_deduction,
            taxable_income_after_deduction,
            taxes_without_deduction,
            taxes_with_deduction,
            credit_amount,
        ) = _property_tax_options(tax_unit, period, parameters)

        # Count changes in the refundable child credits when the filer
        # reduces their New Jersey taxable income with the deduction.
        p_credits = parameters(period).gov.states.nj.tax.income.credits
        ctc_children = tax_unit("nj_ctc_qualifying_children", period) * tax_unit(
            "nj_ctc_eligible", period
        )
        ctc_gain = ctc_children * (
            p_credits.ctc.amount.calc(taxable_income_after_deduction, right=True)
            - p_credits.ctc.amount.calc(taxable_income_before_deduction, right=True)
        )
        rates = p_credits.cdcc.rate
        cdcc_gain = _matched_credit(
            tax_unit, period, rates, taxable_income_after_deduction
        ) - _matched_credit(tax_unit, period, rates, taxable_income_before_deduction)
        if period.start.year >= 2022:
            cdcc_gain = cdcc_gain * _full_year_eligible(tax_unit, period, rates)
        deduction_benefit = (
            taxes_without_deduction - taxes_with_deduction + ctc_gain + cdcc_gain
        )

        # Compare in cents to absorb rounding from float32 taxable income.
        return np.round(deduction_benefit, 2) >= credit_amount


def _property_tax_options(tax_unit, period, parameters):
    p = parameters(period).gov.states.nj.tax.income.main

    deduction = tax_unit("nj_potential_property_tax_deduction", period)

    # calculate taxes without deduction
    filing_status = tax_unit("filing_status", period)
    status = filing_status.possible_values
    taxable_income_before_deduction = tax_unit(
        "nj_taxable_income_before_property_tax_deduction", period
    )
    taxes_without_deduction = nj_income_tax_from_schedules(
        taxable_income_before_deduction, filing_status, p
    )

    # calculate taxes with deduction
    taxable_income_after_deduction = max_(
        0, taxable_income_before_deduction - deduction
    )
    taxes_with_deduction = nj_income_tax_from_schedules(
        taxable_income_after_deduction, filing_status, p
    )

    # calculate credit amount
    credit_amount = parameters(
        period
    ).gov.states.nj.tax.income.credits.property_tax.amount
    separate = filing_status == status.SEPARATE
    credit_amount = credit_amount / (1 + separate)

    return (
        taxable_income_before_deduction,
        taxable_income_after_deduction,
        taxes_without_deduction,
        taxes_with_deduction,
        credit_amount,
    )
