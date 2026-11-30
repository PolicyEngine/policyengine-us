from policyengine_us.model_api import *


class state_and_local_sales_tax_elected(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Federal Schedule A line 5a holds general sales taxes"
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3"

    def formula(tax_unit, period, parameters):
        election = tax_unit("state_and_local_tax_election", period)
        elections = election.possible_values
        line_5a = tax_unit("state_and_local_sales_or_income_tax", period)
        income_tax = add(
            tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
        )
        sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
        # Without a reported election, line 5a holds sales tax only where it
        # equals the sales tax and not the income tax, whether the formula
        # (the larger of the two) or an input supplied it. A tie or a supplied
        # amount that matches neither keeps the income-tax treatment.
        inferred_sales_tax = np.isclose(line_5a, sales_tax) & ~np.isclose(
            line_5a, income_tax
        )
        return where(
            election == elections.NOT_REPORTED,
            inferred_sales_tax,
            election == elections.SALES_TAX,
        )
