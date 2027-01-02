from policyengine_us.model_api import *


# Totals a user can enter in place of the income behind them.
ENTERED_TOTALS = ("adjusted_gross_income", "la_agi", "la_taxable_income")


class la_income_tax_before_non_refundable_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana income tax before non-refundable credits"
    defined_for = StateCode.LA
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=101946",
        "https://www.legis.la.gov/legis/ViewDocument.aspx?d=1235793#page=5",
        # R.S. 47:101(A)(1); 2025 IT-540 instructions, line 13: enter zero
        # if you are not required to file a federal return.
        "https://dam.ldr.la.gov/taxforms/IT540i-WEB-2025-Revised-7-26.pdf#page=3",
        "https://dam.ldr.la.gov/taxforms/IT540WEB-BC-2025-F.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        # R.S. 47:101(A)(1): no Louisiana tax is due for a period in which no
        # federal return is required. The IT-540 has such a filer enter zero
        # tax and still claim the refundable credits.
        #
        # A federal AGI, Louisiana AGI or Louisiana taxable income entered on
        # its own gives the model no gross income, so the federal filing test
        # has nothing to work on. The tax is then charged on the entered
        # total, unless tax_unit_is_required_to_file is entered too.
        simulation = tax_unit.simulation
        total_entered = any(
            has_input_for_period(simulation, variable, period)
            for variable in ENTERED_TOTALS
        )
        filing_requirement_entered = has_input_for_period(
            simulation, "tax_unit_is_required_to_file", period
        )
        if total_entered and not filing_requirement_entered:
            required_to_file = True
        else:
            required_to_file = tax_unit("tax_unit_is_required_to_file", period)
        income = tax_unit("la_taxable_income", period)
        p = parameters(period).gov.states.la.tax.income.main
        if p.flat.applies:
            return required_to_file * income * p.flat.rate
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values

        def tax(amount):
            return select(
                [
                    filing_status == status.SINGLE,
                    filing_status == status.JOINT,
                    filing_status == status.SEPARATE,
                    filing_status == status.SURVIVING_SPOUSE,
                    filing_status == status.HEAD_OF_HOUSEHOLD,
                ],
                [
                    p.by_filing_status.single.calc(amount),
                    p.by_filing_status.joint.calc(amount),
                    p.by_filing_status.separate.calc(amount),
                    p.by_filing_status.surviving_spouse.calc(amount),
                    p.by_filing_status.head_of_household.calc(amount),
                ],
            )

        exemptions = tax_unit("la_exemptions", period)
        if period.start.year < 2021:
            exempt_income_tax = exemptions * p.by_filing_status.single.rates[0]
        else:
            # R.S. 47:295(B) applies exemptions from the lowest bracket up.
            exempt_income_tax = tax(exemptions)
        return required_to_file * max_(tax(income) - exempt_income_tax, 0)
