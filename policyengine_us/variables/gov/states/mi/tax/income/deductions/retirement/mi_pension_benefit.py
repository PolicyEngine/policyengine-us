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


def left_out_of_income(tax_unit, period):
    """Filer retirement income reported in parts but missing from federal totals."""
    person = tax_unit.members
    filer = person("is_tax_unit_head_or_spouse", period)
    pension = person("taxable_public_pension_income", period) + person(
        "taxable_private_pension_income", period
    )
    withdrawals = add(
        person,
        period,
        [
            "taxable_ira_distributions",
            "taxable_401k_distributions",
            "taxable_sep_distributions",
            "taxable_403b_distributions",
            "keogh_distributions",
        ],
    )
    left_out = max_(0, pension - person("taxable_pension_income", period)) + max_(
        0, withdrawals - person("taxable_retirement_distributions", period)
    )
    return tax_unit.sum(filer * left_out)


def pension_benefit_by_return(tax_unit, period, *, subtracted=False):
    """Each return's own entry or, without one, its calculated deduction."""
    name = "mi_pension_benefit"
    benefit = tax_unit(name, period)
    if not has_input_for_period(tax_unit.simulation, name, period):
        return benefit
    calculated = calculated_pension_benefit(tax_unit, period)
    if subtracted:
        # Core fills missing federal totals with zero when another return
        # enters them. Avoid subtracting omitted income twice from AGI.
        # MCL 206.30(1)(p) still reduces the investment limit by the full deduction.
        calculated = max_(0, calculated - left_out_of_income(tax_unit, period))
    return where(reported(tax_unit, name, period), benefit, calculated)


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
