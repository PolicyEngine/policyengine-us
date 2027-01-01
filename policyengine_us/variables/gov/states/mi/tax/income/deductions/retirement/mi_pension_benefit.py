from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def calculated_pension_benefit(tax_unit, period):
    """Each return's retirement deduction, worked out without an entry."""
    tier_one = tax_unit("mi_retirement_benefits_deduction_tier_one", period)
    tier_two = tax_unit("mi_retirement_benefits_deduction_tier_two", period)
    tier_three = tax_unit("mi_retirement_benefits_deduction_tier_three", period)
    expanded = tax_unit("mi_expanded_retirement_benefits_deduction", period)
    standard_deduction = tax_unit("mi_standard_deduction", period)

    # Taxpayers who claim the expanded deduction via the standard deduction
    # (e.g. Tier 2 filers) do not double-claim it as a pension benefit.
    expanded_pension = where(standard_deduction >= expanded, 0, expanded)
    # A pension from work outside Social Security can qualify under both tiers.
    regular_pension = max_(tier_one + tier_three, tier_two)
    return max_(regular_pension, expanded_pension)


def pension_gap(person, period):
    """Each person's public and private pension less the federal pension total."""
    parts = person("taxable_public_pension_income", period) + person(
        "taxable_private_pension_income", period
    )
    return parts - person("taxable_pension_income", period)


def missing_pension(tax_unit, period):
    """Filer pensions that the federal pension total leaves out.

    Core fills a missing total with zero when another return enters one. The
    deductions that read the total take this pension off their cap first.
    """
    person = tax_unit.members
    filer = person("is_tax_unit_head_or_spouse", period)
    missing = max_(0, pension_gap(person, period))
    # An entered gross income or AGI already holds the whole income.
    missing = where(reported(person, "irs_gross_income", period), 0, missing)
    own_agi = reported(tax_unit, "adjusted_gross_income", period)
    return where(own_agi, 0, tax_unit.sum(filer * missing))


def left_out_of_income(tax_unit, period):
    """Filer retirement income that is deducted but missing from federal income."""
    person = tax_unit.members
    filer = person("is_tax_unit_head_or_spouse", period)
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
    left_out = max_(0, withdrawals - person("taxable_retirement_distributions", period))
    # An entered gross income or AGI already holds the whole income.
    own_gross = reported(person, "irs_gross_income", period)
    left_out = where(own_gross, 0, left_out)
    # Tier one reads the pension parts. The tier three military retirement
    # calculations also use the tier one amount, but apply their own caps
    # for missing pensions before this adjustment.
    reads_parts = tax_unit("mi_retirement_benefits_deduction_tier_one_eligible", period)
    if has_input_for_period(person.simulation, "irs_gross_income", period):
        # Core fills a spouse's missing gross income with zero, so a pension that
        # the spouse enters only as the total isn't in AGI.
        total_only = max_(0, -pension_gap(person, period))
        left_out += tax_unit.project(reads_parts) * ~own_gross * total_only
    own_agi = reported(tax_unit, "adjusted_gross_income", period)
    left_out = where(own_agi, 0, tax_unit.sum(filer * left_out))
    return left_out + where(reads_parts, missing_pension(tax_unit, period), 0)


def pension_benefit_by_return(tax_unit, period, *, subtracted=False):
    """Each return's own entry or, without one, its calculated deduction."""
    name = "mi_pension_benefit"
    benefit = tax_unit(name, period)
    if has_input_for_period(tax_unit.simulation, name, period):
        calculated = calculated_pension_benefit(tax_unit, period)
        entered = reported(tax_unit, name, period)
    else:
        calculated = benefit
        entered = np.zeros(tax_unit.count, dtype=bool)
    if subtracted:
        # Core fills missing federal totals with zero when another return
        # enters them, whether or not anybody enters this deduction. MCL
        # 206.30(1)(f) deducts retirement income only to the extent included in AGI.
        # MCL 206.30(1)(p) still reduces the investment limit by the full deduction.
        calculated = max_(0, calculated - left_out_of_income(tax_unit, period))
    return where(entered, benefit, calculated)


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
