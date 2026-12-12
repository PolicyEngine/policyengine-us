from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax_unit.mortgage_interest_structure import (
    mortgage_interest_within_caps,
)


class wi_itemized_deduction_credit_excess_mortgage_interest(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Mortgage interest Wisconsin allows above the federal acquisition-debt limit"
    )
    documentation = (
        "Home mortgage interest and points that Wisconsin's itemized "
        "deduction credit allows beyond the federal deduction, because "
        "Wisconsin applies section 163(h)(3) without subparagraph (F)."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # Item 7: section 163(h)(3), excluding subparagraph (F).
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=3",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/5",
    )

    def formula_2026(tax_unit, period, parameters):
        federal_interest = add(tax_unit, period, ["deductible_mortgage_interest"])
        simulation = tax_unit.simulation
        holder = simulation.get_holder("deductible_mortgage_interest")
        if not holder.is_derived(period, simulation.branch_name):
            # A supplied deduction carries no acquisition-debt detail.
            return np.zeros_like(federal_interest)
        wisconsin_interest = mortgage_interest_within_caps(
            tax_unit, period, parameters, exclude_post_tcja_cap=True
        )
        federal_unit_interest = tax_unit(
            "deductible_mortgage_interest_tax_unit", period
        )
        return max_(0, wisconsin_interest - federal_unit_interest)
