from policyengine_us.model_api import *


class mn_amt_taxable_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota alternative minimum tax (AMT) taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.091#stat.290.091.2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-10/m1mt-26.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1mt_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1mt_22.pdf",
        # 2024 Schedule M1MT, line 12
        "https://www.revenue.state.mn.us/sites/default/files/2025-07/m1mt-24.pdf#page=1",
        # 2024 Schedule M1MT instructions, line 18: adds Schedule M1M line 17,
        # Railroad Retirement Board benefits.
        "https://www.revenue.state.mn.us/sites/default/files/2025-07/m1mt-24.pdf#page=2",
        # 2020 Schedule M1MT instructions, line 4: includes Schedule M1NC
        # line 6, the federal charitable deduction for non-itemizers.
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1mt_20.pdf#page=2",
        # Laws 2023, ch. 1, sec. 22(c)(2) and (d)(2): the addition applies
        # to alternative minimum taxable income.
        "https://www.revisor.mn.gov/laws/2023/0/Session+Law/Chapter/1/",
        # No state may tax Railroad Retirement Act annuities.
        "https://www.law.cornell.edu/uscode/text/45/231m#a",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        fagi = tax_unit("adjusted_gross_income", period)
        # Line 4 adds back the 2020 federal charitable deduction for
        # non-itemizers (Schedule M1NC line 6).
        charitable_addition = tax_unit("charitable_contributions_ald", period)
        itemizing = tax_unit("mn_itemizing", period)
        SOME_DEDUCTIONS = [
            # Source conflict: Follow Minn. Stat. 290.091, subd. 2(a)(2)(i).
            # Draft 2026 M1MT line 11 takes Minnesota's amount, while the
            # Legislature retains the federal section 170 deduction.
            "charitable_deduction",
            "medical_expense_deduction",
            # M1MT line 12 takes the casualty and theft loss from Schedule
            # M1SA line 19, Minnesota's own amount.
            "mn_casualty_loss_deduction",
            # M1MT line 10 takes investment interest from M1SA line 13.
            "investment_interest_expense",
            # M1MT line 14 takes unreimbursed employee expenses above 2% of
            # AGI from M1SA line 23. The model has no M1SA line 20-23 amount
            # yet, so the federal misc_deduction stands in. Its switch turns
            # it off from 2018, and a reform that turns it back on also adds
            # the tax preparation fees that line 23 leaves out.
            # Line 13 (impairment-related work expenses) has no input here.
            "misc_deduction",
        ]
        some_itm_deds = itemizing * add(tax_unit, period, SOME_DEDUCTIONS)
        AMT_SUBTRACTIONS = [
            "us_govt_interest",
            "mn_charity_subtraction",
            "mn_social_security_subtraction",
            "mn_military_pension_subtraction",
            # M1MT line 18 takes Schedule M1M line 17, the Railroad
            # Retirement Board benefits in federal AGI; 45 U.S.C. 231m(a)
            # bars any state tax on them.
            "taxable_railroad_benefits",
        ]
        amt_subs = add(tax_unit, period, AMT_SUBTRACTIONS)
        return fagi + charitable_addition - some_itm_deds - amt_subs
