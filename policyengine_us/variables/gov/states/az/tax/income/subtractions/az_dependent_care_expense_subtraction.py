from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_limit import (
    credit_exclusion,
)


class az_dependent_care_expense_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Arizona dependent care expense subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.azleg.gov/ars/43/01022.htm",
        "https://www.azleg.gov/legtext/57leg/2R/bills/HB4168H.pdf#page=28",
    )

    def formula(tax_unit, period, parameters):
        # Preserve direct queries before Arizona added this subtraction.
        expenses = tax_unit("cdcc_relevant_expenses", period)
        federal_credit = tax_unit("cdcc", period)
        return max_(expenses - federal_credit, 0)

    def formula_2026(tax_unit, period, parameters):
        # A.R.S. 43-1022(34) uses expenses paid or incurred for a qualifying
        # individual. IRC 21(c) and (d) limit only the federal credit base.
        expenses = tax_unit("cdcc_qualified_care_expenses", period)
        excluded = credit_exclusion(tax_unit, period, parameters)
        federal_credit = tax_unit("cdcc", period)
        return max_(expenses - excluded - federal_credit, 0)
