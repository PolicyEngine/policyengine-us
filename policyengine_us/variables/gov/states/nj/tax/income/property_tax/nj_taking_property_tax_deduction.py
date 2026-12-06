from policyengine_us.model_api import *


class nj_taking_property_tax_deduction(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Household taking New Jersey property tax deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53634/53663",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53634/53666",
        "https://lis.njleg.state.nj.us/nxt/gateway.dll/statutes/1/53634/53687",
        "https://pub.njleg.gov/bills/2020/PL21/308_.PDF#page=1",
        # PDF pages 31, 45-46.
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=31",
    )
    defined_for = "nj_property_tax_deduction_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.main

        deduction = tax_unit("nj_potential_property_tax_deduction", period)

        # calculate taxes without deduction
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        taxable_income_before_deduction = tax_unit(
            "nj_taxable_income_before_property_tax_deduction", period
        )
        taxes_without_deduction = select(
            [
                filing_status == status.SINGLE,
                filing_status == status.JOINT,
                filing_status == status.HEAD_OF_HOUSEHOLD,
                filing_status == status.SURVIVING_SPOUSE,
                filing_status == status.SEPARATE,
            ],
            [
                p.single.calc(taxable_income_before_deduction),
                p.joint.calc(taxable_income_before_deduction),
                p.head_of_household.calc(taxable_income_before_deduction),
                p.surviving_spouse.calc(taxable_income_before_deduction),
                p.separate.calc(taxable_income_before_deduction),
            ],
        )

        # calculate taxes with deduction
        taxable_income_after_deduction = max_(
            0, taxable_income_before_deduction - deduction
        )
        taxes_with_deduction = select(
            [
                filing_status == status.SINGLE,
                filing_status == status.JOINT,
                filing_status == status.HEAD_OF_HOUSEHOLD,
                filing_status == status.SURVIVING_SPOUSE,
                filing_status == status.SEPARATE,
            ],
            [
                p.single.calc(taxable_income_after_deduction),
                p.joint.calc(taxable_income_after_deduction),
                p.head_of_household.calc(taxable_income_after_deduction),
                p.surviving_spouse.calc(taxable_income_after_deduction),
                p.separate.calc(taxable_income_after_deduction),
            ],
        )

        # calculate credit amount
        credit_amount = parameters(
            period
        ).gov.states.nj.tax.income.credits.property_tax.amount
        separate = filing_status == status.SEPARATE
        credit_amount = credit_amount / (1 + separate)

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
        federal_cdcc = tax_unit("cdcc", period)
        cdcc_gain = federal_cdcc * (
            p_credits.cdcc.rate.calc(taxable_income_after_deduction, right=True)
            - p_credits.cdcc.rate.calc(taxable_income_before_deduction, right=True)
        )
        deduction_benefit = (
            taxes_without_deduction - taxes_with_deduction + ctc_gain + cdcc_gain
        )

        # Compare in cents to absorb rounding from float32 taxable income.
        return np.round(deduction_benefit, 2) >= credit_amount
