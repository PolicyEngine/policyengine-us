from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax_unit.mortgage_interest_structure import (
    mortgage_interest_within_caps,
)


class mn_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_21_0.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_22.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2024-02/m1-inst-22.pdf",
        # 2024 Schedule M1SA, line 19, and the line 26 limitation worksheets
        # PDF pages 1, 8
        "https://www.revenue.state.mn.us/sites/default/files/2024-12/m1sa-24.pdf#page=1",
        # Minn. Stat. § 290.0122, subd. 2(d) and subd. 8
        "https://www.revisor.mn.gov/statutes/cite/290.0122",
        # 2026 Schedule M1SA, lines 1-4 (medical expenses) and the line 26
        # instructions (every expense allowed as an other miscellaneous one)
        # PDF pages 1, 8-9
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1sa-26.pdf#page=1",
        # 2018 Schedule M1SA, mortgage interest and Worksheet for Line 28
        # PDF pages 4, 8
        "https://www.revisor.mn.gov/statutes/2019/cite/290.993",
        "https://www.revenue.state.mn.us/sites/default/files/2021-11/m1sa_18.pdf#page=4",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # 2021 Form M1 instructions say:
        #   You may claim the Minnesota standard deduction or itemize
        #   your deductions on your Minnesota return. You will generally
        #   pay less Minnesota income tax if you take the larger of your
        #   itemized or standard deduction.
        # ... calculate pre-limitation itemized deductions
        # Minn. Stat. 290.0122, subd. 5(3), excludes mortgage insurance
        # premiums from interest even when deductible federally. Remove
        # only the federal amount included, after its AGI phase-out.
        disallowed_interest = parameters(
            period
        ).gov.states.mn.tax.income.deductions.itemized.disallowed_interest_components
        itm_deds_less_salt = tax_unit("itemized_deductions_less_salt", period)
        if disallowed_interest:
            itm_deds_less_salt = itm_deds_less_salt - add(
                tax_unit, period, disallowed_interest
            )
        if period.start.year == 2018:
            # Section 290.993 retains the pre-TCJA limit for interest and points.
            federal_interest = tax_unit("deductible_mortgage_interest_tax_unit", period)
            state_interest = mortgage_interest_within_caps(
                tax_unit, period, parameters, exclude_post_tcja_cap=True
            )
            itm_deds_less_salt = itm_deds_less_salt + (
                state_interest - federal_interest
            )
        property_taxes = tax_unit("mn_property_tax_deduction", period)
        charity_adjustment = tax_unit("mn_charitable_deduction", period) - tax_unit(
            "charitable_deduction", period
        )
        # Schedule M1SA line 19 takes Minnesota's own casualty and theft loss
        # (Schedule M1CAT) in place of the federal one, which is limited to
        # declared disasters from 2018.
        federal_casualty_loss = tax_unit("casualty_loss_deduction", period)
        mn_casualty_loss = tax_unit("mn_casualty_loss_deduction", period)
        # Minn. Stat. 290.0122, subd. 6, and M1SA lines 1-4: the medical
        # deduction uses Minnesota's own floor in place of the federal one.
        federal_medical = tax_unit("medical_expense_deduction", period)
        mn_medical = tax_unit("mn_medical_expense_deduction", period)
        # Minn. Stat. 290.0122 lists the deductions Minnesota allows. Its
        # miscellaneous deductions (subd. 9) leave out the educator expenses
        # that federal law itemizes from 2026.
        federal_educator_expenses = tax_unit(
            "itemized_educator_expense_deduction", period
        )
        # From 2018 Minnesota keeps miscellaneous deductions that federal law
        # suspends (2018 M1SA lines 19-24; Minn. Stat. 290.0122, subd. 7).
        federal_misc = tax_unit("misc_deduction", period)
        mn_misc = tax_unit("mn_misc_deduction", period)
        mn_itm_deds = (
            itm_deds_less_salt
            - federal_misc
            + mn_misc
            - federal_casualty_loss
            + mn_casualty_loss
            - federal_medical
            + mn_medical
            - federal_educator_expenses
            + property_taxes
            + charity_adjustment
        )
        # ... calculate itemized deductions offset
        p = parameters(period).gov.states.mn.tax.income.deductions.itemized
        # Minn. Stat. 290.0122, subd. 2(d), and the M1SA line 26 worksheets
        # (step 2: lines 4, 13 and 19) leave medical expenses, investment
        # interest and casualty and theft losses out of the reduction. M1SA
        # line 13 is the investment interest that interest_deduction holds.
        # Subd. 8 also leaves wagering losses out. The casualty amount is
        # Minnesota's own.
        exempt_deds = add(
            tax_unit,
            period,
            [
                "mn_medical_expense_deduction",
                "investment_interest_expense_deduction",
                "mn_casualty_loss_deduction",
                "wagering_losses_deduction",
            ],
        )
        net_deds = max_(0, mn_itm_deds - exempt_deds)
        filing_status = tax_unit("filing_status", period)
        lower_reduction_rate = p.reduction.excess_agi_fraction.low
        lower_reduction_threshold = p.reduction.agi_threshold.low[filing_status]
        agi = tax_unit("adjusted_gross_income", period)
        lower_excess = max_(0, agi - lower_reduction_threshold)
        alternate_reduction_amount = p.reduction.alternate.rate * net_deds
        if p.alternate_reduction_applies:
            higher_reduction_threshold = p.reduction.agi_threshold.high[filing_status]

            spread = higher_reduction_threshold - lower_reduction_threshold
            lower_reduction_amount = lower_reduction_rate * min_(lower_excess, spread)
            higher_reduction_rate = p.reduction.excess_agi_fraction.high
            higher_excess = max_(0, agi - higher_reduction_threshold)
            higher_reduction_amount = higher_reduction_rate * higher_excess
            main_reduction_amount = lower_reduction_amount + higher_reduction_amount
            alternate_reduction_applies = agi > p.reduction.alternate.income_threshold
            smaller_reduction_amount = min_(
                alternate_reduction_amount, main_reduction_amount
            )
            reduction = where(
                alternate_reduction_applies,
                alternate_reduction_amount,
                smaller_reduction_amount,
            )
        else:
            # ... calculate pre-limitation amount
            excess_agi = max_(0, agi - lower_reduction_threshold)
            main_reduction_amount = lower_reduction_rate * excess_agi
            reduction = min_(alternate_reduction_amount, main_reduction_amount)
            if p.reduction.limited_to_standard_deduction:
                # 2018 Minn. Stat. 290.0131, subd. 12(a), and M1SA line 28
                # worksheet, steps 12-17: the reduction stops at the
                # standard deduction.
                standard_deduction = tax_unit("mn_standard_deduction", period)
                reduction = min_(reduction, max_(0, mn_itm_deds - standard_deduction))
        return max_(0, mn_itm_deds - reduction)
