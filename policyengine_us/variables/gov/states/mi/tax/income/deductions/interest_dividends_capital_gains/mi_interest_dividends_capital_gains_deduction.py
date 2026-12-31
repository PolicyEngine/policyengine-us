from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class mi_interest_dividends_capital_gains_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan interest, dividends, and capital gains deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Michigan interest, dividends, and capital gains deduction of qualifying age."
    )
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",  # (1)(p)
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=16",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf#page=17",
    )
    defined_for = "mi_interest_dividends_capital_gains_deduction_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.mi.tax.income.deductions.interest_dividends_capital_gains

        # Core deduction based on filing status.
        filing_status = tax_unit("filing_status", period)
        person = tax_unit.members

        # Senior citizens may subtract interest, dividends, and capital gains included in AGI.
        # A tax unit dependent's are on the dependent's own return, not in the
        # filer's AGI, so only the head's and spouse's count.
        income = tax_unit_non_dep_add(tax_unit, period, p.income_types)
        if not above_the_line(parameters, period, ["loss_ald"]):
            # A reform repealed the loss deduction, so federal AGI includes
            # each filer's gains with no loss taken off (irs_gross_income).
            filer = ~person("is_tax_unit_dependent", period)
            income = income + tax_unit.sum(
                filer * max_(0, -person("capital_gains", period))
            )
        # Schedule 1 line 28 worksheet, line 3, subtracts the full line 27
        # retirement deduction. Military retirement is deducted separately.
        pension = tax_unit("mi_pension_benefit", period)
        if has_input_for_period(tax_unit.simulation, "mi_pension_benefit", period):
            # Core stores zero for a return that enters nothing when another one
            # enters this amount. Filers born before 1946 are in tier one.
            pension = where(
                reported(tax_unit, "mi_pension_benefit", period),
                pension,
                tax_unit("mi_retirement_benefits_deduction_tier_one", period),
            )
        military = person("mi_military_retirement_subtraction", period)
        elderly_disabled_credit = tax_unit("elderly_disabled_credit", period)

        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        reductions = (
            pension
            + tax_unit.sum(military * is_head_or_spouse)
            + elderly_disabled_credit
        )
        reduced_amount = max_(0, p.amount[filing_status] - reductions)

        if period.start.year < 2022:
            return min_(reduced_amount, income)
        # Only a positive worksheet amount carries to Schedule 1.
        return max_(0, min_(reduced_amount, income))
