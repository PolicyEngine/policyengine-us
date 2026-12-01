from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.charitable_deduction import (
    charitable_deduction_before_floor_given_contribution_base,
)


class wi_itemized_deduction_credit_charitable_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction for Wisconsin's itemized deduction credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/5",
        # Wis. Stat. 71.01(6)(n): the Internal Revenue Code as amended to
        # December 31, 2022, for taxable years beginning after 2022.
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/6/n",
        # Wisconsin Tax Bulletin 234, item 8: Wisconsin has not adopted the
        # 0.5% floor, and the deduction generally cannot exceed 50% of the
        # contribution base. PDF page 3
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=3",
        # PDF pages 2, 17
        "https://www.revenue.wi.gov/TaxForms2020/2020-Form1-inst.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1-Inst.pdf#page=16",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        return tax_unit("charitable_deduction", period)

    def formula_2020(tax_unit, period, parameters):
        charitable = tax_unit("charitable_deduction", period)
        # Gifts claimed on federal Form 1040 line 10b; zero for itemizers.
        claimed_above_the_line = tax_unit("charitable_contributions_ald", period)
        return max_(0, charitable - claimed_above_the_line)

    def formula_2021(tax_unit, period, parameters):
        return tax_unit("charitable_deduction", period)

    def formula_2026(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.wi.tax.income.credits.itemized_deduction.charity.ceiling
        return charitable_deduction_before_floor_given_contribution_base(
            tax_unit,
            period,
            parameters,
            tax_unit("wi_itemized_deduction_credit_contribution_base", period),
            ceiling_all=p.all,
            non_50_pct_cash_add_back=p.non_50_pct_cash_add_back,
            # Wisconsin's Code date, December 31, 2022, predates section 25F,
            # so credited scholarship gifts stay in the cash base.
            cash_50_variable="charitable_cash_donations_50_pct_after_state_credits",
        )
