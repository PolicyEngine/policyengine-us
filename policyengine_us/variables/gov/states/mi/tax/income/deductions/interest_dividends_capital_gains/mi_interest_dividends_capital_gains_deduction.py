from policyengine_us.model_api import *


class mi_interest_dividends_capital_gains_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan interest, dividends, and capital gains deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "For eligible Michigan seniors, enter Form 1099-DIV box 2a distributions "
        "in non_sch_d_capital_gains when filing without Schedule D."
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
        distributions = max_(0, person("non_sch_d_capital_gains", period))
        income = tax_unit_non_dep_add(tax_unit, period, p.income_types) + tax_unit.sum(
            distributions * person("is_tax_unit_head_or_spouse", period)
        )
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
        # 2025 MI-1040 booklet, p. 17, worksheet line 3 uses Schedule 1
        # line 27. Only qualifying IRA withdrawals count on Form 4884,
        # even when an older spouse qualifies the return for this deduction.
        retirement_sources = parameters(
            period
        ).gov.states.mi.tax.income.deductions.retirement_benefits.sources
        ira_sources = [
            "taxable_ira_distributions",
            "taxable_roth_conversions",
            "taxable_sep_distributions",
        ]
        other_sources = [s for s in retirement_sources if s not in ira_sources]
        p_irs = parameters(period).gov.irs.income.exemption.traditional_distribution
        ira_eligible = (person("age", period) >= p_irs.age_threshold) | person(
            "is_disabled", period
        )
        reductions_pay = (
            add(person, period, ["mi_military_retirement_subtraction", *other_sources])
            + add(person, period, ira_sources) * ira_eligible
        )
        elderly_disabled_credit = tax_unit("elderly_disabled_credit", period)

        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        reductions = (
            tax_unit.sum(reductions_pay * is_head_or_spouse) + elderly_disabled_credit
        )
        reduced_amount = max_(0, p.amount[filing_status] - reductions)

        if period.start.year < 2022:
            return min_(reduced_amount, income)
        # Only a positive worksheet amount carries to Schedule 1.
        return max_(0, min_(reduced_amount, income))
