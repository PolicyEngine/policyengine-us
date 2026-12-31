from policyengine_us.model_api import *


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
        # The Schedule 1 worksheet reduces the maximum by:
        # line 2, the military (including Michigan National Guard) retirement
        # subtraction (Schedule 1, line 11);
        # line 3, the whole retirement and pension benefits deduction
        # (Schedule 1, line 27), which includes IRA and employer-plan
        # distributions and Roth conversions, not only pension income;
        # line 4, the federal credit for the elderly and totally and
        # permanently disabled.
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        military_retirement = tax_unit.sum(
            person("mi_military_retirement_subtraction", period) * is_head_or_spouse
        )
        retirement_deduction = tax_unit("mi_pension_benefit", period)
        elderly_disabled_credit = tax_unit("elderly_disabled_credit", period)

        reductions = (
            military_retirement + retirement_deduction + elderly_disabled_credit
        )
        reduced_amount = max_(0, p.amount[filing_status] - reductions)

        if period.start.year < 2022:
            return min_(reduced_amount, income)
        # Only a positive worksheet amount carries to Schedule 1.
        return max_(0, min_(reduced_amount, income))
