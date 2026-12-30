from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax_unit.mortgage_interest_structure import (
    mortgage_interest_within_caps,
)


class ar_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arkansas interest deduction before insurance premium exclusions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        # Act 155 of 2017, section 19 adopts IRC 163 as of January 1, 2017.
        "https://arkleg.state.ar.us/Home/FTPDocument?path=%2FACTS%2F2017R%2FPublic%2FACT155.pdf#page=9",
        "https://www.irs.gov/pub/irs-prior/p936--2025.pdf#page=13",
    )

    def formula(tax_unit, period, parameters):
        # Adjust only the debt limit. Preserve other interest and leave the
        # AR3 insurance premium exclusion to the itemized deduction formulas.
        interest = tax_unit("interest_deduction", period)
        federal = mortgage_interest_within_caps(tax_unit, period, parameters)
        arkansas = mortgage_interest_within_caps(
            tax_unit, period, parameters, exclude_post_tcja_cap=True
        )
        return interest + (arkansas - federal)
