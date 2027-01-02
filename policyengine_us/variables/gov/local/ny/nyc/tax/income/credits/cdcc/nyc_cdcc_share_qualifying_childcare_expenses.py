from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
    childcare_charge_allocation,
)
from policyengine_us.variables.gov.states.ny.tax.income.credits.cdcc.ny_cdcc_max import (
    ny_childcare_allocation,
)


class nyc_cdcc_share_qualifying_childcare_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Share of Childcare expenses that qualify towards NYC CDCC"
    unit = USD
    definition_period = YEAR
    unit = "/1"
    defined_for = "in_nyc"

    def formula(tax_unit, period, parameters):
        # Get the total expenses for children that qualify towards the NYC CDCC.
        # Line 23 on Form IT-216.
        childcare_expenses_for_children_under_four = tax_unit(
            "nyc_cdcc_age_restricted_expenses", period
        )
        # Worksheet 2 divides line 23 by line 3a, including adult care.
        # A known or bounded line 3a can still have an estimated line 23.
        allocation = childcare_charge_allocation(tax_unit, period)
        usable, exact, _ = allocation
        childcare, net_known = ny_childcare_allocation(tax_unit, period, allocation)
        paid = tax_unit("tax_unit_childcare_expenses", period)
        reduced = usable & (annual_charge_cents(childcare) < annual_charge_cents(paid))
        known = (
            exact
            | net_known
            | reduced
            | (childcare_expenses_for_children_under_four == childcare)
        )
        total = childcare + where(known, add(tax_unit, period, ["care_expenses"]), 0)
        # Return the share of childcare expenses for children under age four
        # avoiding array divide-by-zero warning by not using where() function
        share = np.zeros_like(total)
        mask = total > 0
        share[mask] = childcare_expenses_for_children_under_four[mask] / total[mask]
        return share
