from policyengine_us.model_api import *


_FOURTH_BRACKET_INDEX = 3


def _table_b_tax(taxable_income, schedule, p):
    # N.J.S.A. 54A:2-1(a) gives the fourth bracket its own base.
    # The next bracket has a separate base, so the adjustment ends here.
    lower = schedule.thresholds[_FOURTH_BRACKET_INDEX]
    upper = schedule.thresholds[_FOURTH_BRACKET_INDEX + 1]
    rate = schedule.rates[_FOURTH_BRACKET_INDEX]
    return where(
        (taxable_income > lower) & (taxable_income <= upper),
        p.table_b_fourth_bracket_base_tax + rate * (taxable_income - lower),
        schedule.calc(taxable_income),
    )


def nj_income_tax_by_status(taxable_income, filing_status, p):
    status = filing_status.possible_values
    return select(
        [
            filing_status == status.SINGLE,
            filing_status == status.JOINT,
            filing_status == status.HEAD_OF_HOUSEHOLD,
            filing_status == status.SURVIVING_SPOUSE,
            filing_status == status.SEPARATE,
        ],
        [
            p.single.calc(taxable_income),
            _table_b_tax(taxable_income, p.joint, p),
            _table_b_tax(taxable_income, p.head_of_household, p),
            _table_b_tax(taxable_income, p.surviving_spouse, p),
            p.separate.calc(taxable_income),
        ],
    )


class nj_main_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey income tax"
    unit = USD
    definition_period = YEAR
    reference = "https://pub.njleg.state.nj.us/Bills/2020/PL20/94_.HTM"
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        taxable_income = tax_unit("nj_taxable_income", period)
        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.states.nj.tax.income.main
        return nj_income_tax_by_status(taxable_income, filing_status, p)
