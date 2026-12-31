from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def calculated_pension_benefit(tax_unit, period):
    """Each return's retirement deduction, worked out without an entry."""
    tier_one = tax_unit("mi_retirement_benefits_deduction_tier_one", period)
    tier_three = tax_unit("mi_retirement_benefits_deduction_tier_three", period)
    expanded = tax_unit("mi_expanded_retirement_benefits_deduction", period)
    standard_deduction = tax_unit("mi_standard_deduction", period)

    # Taxpayers who claim the expanded deduction via the standard deduction
    # (e.g. Tier 2 filers) do not double-claim it as a pension benefit.
    expanded_pension = where(standard_deduction >= expanded, 0, expanded)
    return max_(tier_one + tier_three, expanded_pension)


def pension_benefit_by_return(tax_unit, period):
    """Each return's own entry or, without one, its calculated deduction."""
    name = "mi_pension_benefit"
    benefit = tax_unit(name, period)
    if not has_input_for_period(tax_unit.simulation, name, period):
        return benefit
    # Core stores zero for a return that enters nothing when another one
    # enters this amount.
    return where(
        reported(tax_unit, name, period),
        benefit,
        calculated_pension_benefit(tax_unit, period),
    )


class mi_pension_benefit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan pension benefit"
    unit = USD
    definition_period = YEAR
    documentation = "Michigan retirement and pension benefits of qualifying age."
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=18",
        "https://web.archive.org/web/20250202214915/https://www.michigan.gov/taxes/iit/retirement-and-pension-benefits",
    )
    defined_for = StateCode.MI

    def formula(tax_unit, period, parameters):
        return calculated_pension_benefit(tax_unit, period)
