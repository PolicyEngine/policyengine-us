from policyengine_us.model_api import *


class mn_amt_taxable_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota alternative minimum tax (AMT) taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.091#stat.290.091.2",
        # 2026 Schedule M1MT, lines 1-20, and its line 4 and 18 instructions
        # PDF pages 1-2
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1mt-26.pdf#page=1",
        # 2017 Schedule M1MT, lines 9-13
        "https://web.archive.org/web/20180417091248/http://www.revenue.state.mn.us/Forms_and_Instructions/m1mt_17.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1mt_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1mt_22.pdf",
        # 2024 Schedule M1MT, line 12
        "https://www.revenue.state.mn.us/sites/default/files/2025-07/m1mt-24.pdf#page=1",
        # 2020 Schedule M1MT instructions, line 4: includes Schedule M1NC
        # line 6, the federal charitable deduction for non-itemizers.
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1mt_20.pdf#page=2",
        # Laws 2023, ch. 1, sec. 22(c)(2) and (d)(2): the addition applies
        # to alternative minimum taxable income.
        "https://www.revisor.mn.gov/laws/2023/0/Session+Law/Chapter/1/",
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
            # 290.091, subd. 2(a)(2)(ii) keeps the medical deduction allowed
            # in federal alternative minimum taxable income, the federal
            # section 213 amount. The Minnesota floor of 290.0122, subd. 6,
            # applies to the Minnesota itemized deduction only, while 2026
            # M1MT line 9 takes M1SA line 4. The model follows 290.091;
            # the backlog of candidates lists the question.
            "medical_expense_deduction",
            # M1MT line 12 takes the casualty and theft loss from Schedule
            # M1SA line 19, Minnesota's own amount.
            "mn_casualty_loss_deduction",
            # M1MT line 10 takes investment interest from M1SA line 13.
            "investment_interest_expense_deduction",
            # Line 13 (impairment-related work expenses) has no input here.
        ]
        # Minnesota's minimum tax never deducts investment fees and similar
        # expenses: the 2017 M1MT has no line for them (lines 9-13), and line
        # 14 of later years takes employee expenses only.
        if period.start.year >= 2019:
            # M1MT line 14 takes unreimbursed employee expenses above 2% of
            # AGI from M1SA line 23.
            misc = tax_unit("mn_misc_deduction", period)
        elif period.start.year >= 2015:
            # M1MT lines 9-13 exclude ordinary employee expenses too.
            misc = 0
        else:
            # Take the fees out of the federal misc_deduction, which counts
            # them above its 2% floor and is off from 2018.
            federal_misc = tax_unit("misc_deduction", period)
            investment_fees = tax_unit_non_dep_sum(
                "other_limited_miscellaneous_deductions", tax_unit, period
            )
            misc = max_(0, federal_misc - investment_fees)
        some_itm_deds = itemizing * (add(tax_unit, period, SOME_DEDUCTIONS) + misc)
        # 290.091, subd. 2(a)(6) and M1MT line 4. The 290.091 definition
        # starts from federal alternative minimum taxable income under the
        # Internal Revenue Code as amended through May 1, 2026 (290.01,
        # subd. 31), so it also adds back the early childhood educator
        # deduction, which 2026 M1MT line 4 leaves out. The model follows
        # 290.091; the backlog of candidates lists the question.
        AMT_ADDITIONS = [
            "mn_additions_included_in_amt",
            "mn_early_childhood_educator_expense_addition",
        ]
        amt_adds = add(tax_unit, period, AMT_ADDITIONS)
        # 290.091, subd. 2(a), clauses (i), (ii) and (iv); M1MT lines 14-18.
        # Each clause takes the amount subtracted under 290.0132, so only the
        # subtractions Minnesota allows that year count, as in
        # mn_marriage_credit_earned_income (the public pension subtraction
        # starts in 2023).
        subtractions = parameters(period).gov.states.mn.tax.income.subtractions.sources
        AMT_SUBTRACTIONS = [
            # M1MT line 17 (M1M line 16)
            "us_govt_interest",
            # M1MT line 15 (federal Schedule 1 line 1)
            "tax_unit_salt_refund_income",
            # M1MT line 18: M1M lines 13, 14, 22, 27 and 31
            "mn_charity_subtraction",
            "mn_social_security_subtraction",
            "mn_active_duty_military_pay_subtraction",
            "mn_military_pension_subtraction",
            "mn_public_pension_subtraction",
            # M1MT lines 16 and 18: the subtractions the model does not
            # calculate
            "mn_subtractions_included_in_amt",
        ]
        amt_subs = add(
            tax_unit,
            period,
            [name for name in AMT_SUBTRACTIONS if name in subtractions],
        )
        return fagi + charitable_addition + amt_adds - some_itm_deds - amt_subs
