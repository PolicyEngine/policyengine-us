from policyengine_us.model_api import *


class wi_itemized_deduction_credit_section_68_reduction(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Section 68 reduction of Wisconsin itemized deductions eligible for the credit"
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/6/n",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/07/5",
        "https://www.govinfo.gov/content/pkg/USCODE-2022-title26/html/USCODE-2022-title26-subtitleA-chap1-subchapB-partI-sec68.htm",
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/234-07-31-WTB.pdf#page=3",
        "https://www.revenue.wi.gov/TaxForms2017through2019/2017-Form1-Inst.pdf#page=31",
    )

    def formula_2026(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized
        limitation = p.limitation
        filing_status = tax_unit("filing_status", period)
        agi = tax_unit("wi_itemized_deduction_credit_contribution_base", period)

        # The worksheet excludes investment interest, medical expenses,
        # and casualty, theft and wagering losses from the limitation.
        interest = add(
            tax_unit,
            period,
            [
                "interest_deduction",
                "wi_itemized_deduction_credit_excess_mortgage_interest",
            ],
        )
        excluded_interest = add(
            tax_unit,
            period,
            ["investment_interest_expense", "deductible_mortgage_insurance_premiums"],
        )
        limited_credit_deductions = max_(0, interest - excluded_interest) + add(
            tax_unit,
            period,
            [
                "wi_itemized_deduction_credit_charitable_deduction",
                "claim_of_right_deduction",
            ],
        )

        # Uncapped section 164 taxes and section 67 miscellaneous deductions
        # affect the worksheet share even though the credit excludes them.
        misc_expenses = tax_unit("total_misc_deductions", period)
        misc_deduction = max_(0, misc_expenses - p.misc.floor * agi)
        limited_deductions = (
            limited_credit_deductions + tax_unit("salt", period) + misc_deduction
        )
        # Section 68(b)(1)(D) gives separate filers half the joint amount.
        separate = filing_status == filing_status.possible_values.SEPARATE
        applicable_amount = where(
            separate,
            limitation.applicable_amount["JOINT"] / 2,
            limitation.applicable_amount[filing_status],
        )
        agi_excess = max_(0, agi - applicable_amount)
        reduction = min_(
            agi_excess * limitation.agi_rate,
            limited_deductions * limitation.itemized_deduction_rate,
        )
        # Use the 2017 worksheet's four-place share and the legacy
        # CBO threshold forecasts pending the 2026 Schedule I instructions.
        divisor = where(limited_deductions > 0, limited_deductions, 1)
        allowed_share = np.round(1 - reduction / divisor, 4)
        return limited_credit_deductions * (1 - allowed_share)
