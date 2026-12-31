from policyengine_us.model_api import *


def filer_state_and_local_income_tax(tax_unit, period):
    # "Taxes are deductible only by the person upon whom they are imposed", so
    # a dependent's contribution belongs on the dependent's own return.
    return tax_unit_non_dep_add(
        tax_unit,
        period,
        [
            "state_withheld_income_tax",
            "local_income_tax",
            "co_famli_employer_pickup",
            "md_employee_famli_contribution",
            "md_famli_employer_pickup",
        ],
    )


class state_and_local_sales_or_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "State and local sales or income tax"
    unit = USD
    reference = (
        "https://www.irs.gov/pub/irs-drop/rr-25-04.pdf#page=26",
        "https://www.ecfr.gov/current/title-26/section-1.164-1#p-1.164-1(a)",
    )

    def formula(tax_unit, period, parameters):
        # Only sales or income tax can be itemized, but not both.
        income_tax = filer_state_and_local_income_tax(tax_unit, period)
        sales_tax = tax_unit("state_and_local_sales_tax", period)
        election = tax_unit("state_and_local_tax_election", period)
        elections = election.possible_values
        return select(
            [election == elections.INCOME_TAX, election == elections.SALES_TAX],
            [max_(income_tax, 0), max_(sales_tax, 0)],
            default=max_(income_tax, sales_tax),
        )
