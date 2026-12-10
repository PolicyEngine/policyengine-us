from policyengine_us.model_api import *


class tx_ceap(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas Comprehensive Energy Assistance Program (CEAP) benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "tx_ceap_eligible"
    reference = (
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/ceap/docs/24-LIHEAP-Plan.pdf#page=11",
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/docs/25-LIHEAP-Plan-DRAFT_0.pdf",
        "https://liheapch.acf.gov/docs/2026/state-plans/TX_Plan_2026.pdf#page=16",
        # PDF pages 10, 16
        "https://liheapch.acf.gov/docs/2027/state-plans/TX_Plan_2027.pdf#page=10",
        # 10 TAC 6.309(i)(1)(B)-(C): bill limit for non-vulnerable households.
        "https://www.law.cornell.edu/regulations/texas/10-Tex-Admin-Code-SS-6-309",
        # TDHCA CEAP FAQ, PDF pages 4, 7: up to 6 months for non-vulnerable
        # households; two fuel sources paid in one month count as one month.
        "https://www.tdhca.texas.gov/sites/default/files/community-affairs/ceap/docs/CEAP-FAQ_0.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.tdhca.ceap.utility_assistance

        income = spm_unit("tx_ceap_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)

        # Determine FPG ratio for income bracket
        fpg_ratio = where(fpg > 0, income / fpg, 0)

        # Maximum utility assistance by income bracket
        # per 10 TAC 6.309(e).
        max_amount = select(
            [
                fpg_ratio <= p.income_bracket.low,
                fpg_ratio <= p.income_bracket.mid,
            ],
            [
                p.max_amount.low_income,
                p.max_amount.mid_income,
            ],
            default=p.max_amount.high_income,
        )

        # Benefit is capped by actual energy expenses
        energy_expenses = add(
            spm_unit,
            period,
            ["electricity_expense", "gas_expense"],
        )

        # Per 10 TAC 6.309(i)(1)(B)-(C), Vulnerable Population Households
        # can receive benefits for all remaining bills in the program year,
        # while other households are limited to six bills. Bills are
        # monthly, so the limit covers that share of annual energy costs. The
        # TDHCA CEAP FAQ counts electricity and gas paid for one month as one
        # month's payment, so the share applies to both fuels together.
        vulnerable = spm_unit("tx_ceap_vulnerable_household", period)
        bill_share = min_(p.non_vulnerable_bill_limit / MONTHS_IN_YEAR, 1)
        payable_expenses = where(
            vulnerable, energy_expenses, energy_expenses * bill_share
        )

        return min_(max_amount, payable_expenses)
