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
        # The maximum amount of the deduction must be reduced by any deduction for
        # Military (including Michigan National Guard) retirement benefits
        # Public and private retirement and pension benefits
        # Amount used for the federal credit for the elderly and totally and permanently disabled
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        military = tax_unit.sum(
            person("mi_military_retirement_subtraction", period) * is_head_or_spouse
        )
        # Schedule 1 line 27 includes qualifying plan withdrawals and itemized
        # pensions. Keep pensions entered only as a total without counting
        # itemized pensions twice.
        pensions = tax_unit.sum(
            person("taxable_pension_income", period) * is_head_or_spouse
        )
        retirement = max_(
            pensions, tax_unit("mi_retirement_benefits_deduction_tier_one", period)
        )
        elderly_disabled_credit = tax_unit("elderly_disabled_credit", period)

        reductions = military + retirement + elderly_disabled_credit
        reduced_amount = max_(0, p.amount[filing_status] - reductions)

        if above_the_line(parameters, period, ["loss_ald"]):
            # Michigan worksheet line 7 counts only income included in AGI.
            # Add back the net loss that 26 U.S.C. 1211(b) disallows this year.
            gains = tax_unit_non_dep_sum("capital_gains", tax_unit, period)
            # Capital gain distributions also absorb losses.
            distributions = tax_unit_non_dep_sum(
                "non_sch_d_capital_gains", tax_unit, period
            )
            gains = gains + max_(0, distributions)
            limit = parameters(period).gov.irs.ald.loss.capital.max[filing_status]
            income = income + max_(0, -gains - limit)

        # Only a positive worksheet amount carries to Schedule 1.
        return max_(0, min_(reduced_amount, income))
