from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_inputs import (
    NO_REPORTED_ELECTION,
    NO_REPORTED_TAX,
)


class state_and_local_sales_tax_elected(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Elect state and local general sales taxes on federal Schedule A"
    definition_period = YEAR
    reference = "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3"

    def formula(tax_unit, period, parameters):
        election = tax_unit("reported_state_and_local_sales_tax_election", period)
        combined = tax_unit("reported_state_and_local_sales_or_income_tax", period)
        has_election = election != NO_REPORTED_ELECTION
        # Virginia historically treats a combined amount as income tax when
        # the return gives no election.
        choose_larger = ~has_election & (combined == NO_REPORTED_TAX)
        if not choose_larger.any():
            return election == 1
        income_tax = add(
            tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
        )
        sales_tax = add(tax_unit, period, ["state_sales_tax", "local_sales_tax"])
        return where(choose_larger, sales_tax > income_tax, election == 1)
