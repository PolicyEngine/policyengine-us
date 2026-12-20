from policyengine_us.model_api import *
from policyengine_us.tools.or_kicker import (
    OR_MISSING_REPORTED_THRESHOLD,
    REPORTED_OR_TAX_BEFORE_CREDITS,
    read_or_tax_input,
)


class or_income_tax_before_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR income tax before credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2021.pdf#page=18",
        "https://www.oregonlegislature.gov/bills_laws/ors/ors316.html",  # Subsection 316.037
    )

    def formula(tax_unit, period, parameters):
        reported = read_or_tax_input(tax_unit, REPORTED_OR_TAX_BEFORE_CREDITS, period)
        if reported is not None and np.all(reported > OR_MISSING_REPORTED_THRESHOLD):
            return reported

        in_oregon = tax_unit.household(StateCode.OR.value, period)
        if not np.any(in_oregon):
            calculated = 0
        else:
            filing_status = tax_unit("filing_status", period)
            statuses = filing_status.possible_values
            income = tax_unit("or_taxable_income", period)
            rates = parameters(period).gov.states["or"].tax.income.rates
            calculated_tax = select(
                [
                    filing_status == statuses.SINGLE,
                    filing_status == statuses.JOINT,
                    filing_status == statuses.HEAD_OF_HOUSEHOLD,
                    filing_status == statuses.SEPARATE,
                    filing_status == statuses.SURVIVING_SPOUSE,
                ],
                [
                    rates.single.calc(income),
                    rates.joint.calc(income),
                    rates.head_of_household.calc(income),
                    rates.separate.calc(income),
                    rates.surviving_spouse.calc(income),
                ],
            )
            calculated = where(in_oregon, calculated_tax, 0)
        if reported is not None:
            return where(reported > OR_MISSING_REPORTED_THRESHOLD, reported, calculated)
        return calculated
