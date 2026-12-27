from policyengine_us.model_api import *


class fl_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Florida Medicaid LTSS modeled income exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Derives the Fla. Admin. Code Ann. R. 65A-1.713(2) and DCF ESS "
        "Manual §§1840.1000-1840.1006 income exclusions for Florida "
        "Institutional Care Program eligibility: interest and dividends on "
        "countable and federally excluded resources (less countable "
        "investment income such as interest on an asset-excluded mortgage "
        "reported in fl_medicaid_ltss_countable_interest_and_dividends), "
        "plus other statutory exclusions reported in "
        "fl_medicaid_ltss_other_excluded_income (such as qualifying "
        "infrequent/irregular income and VA Aid and Attendance, Housebound, "
        "or Unreimbursed Medical Expense payments). Exclusions are capped at "
        "unearned income remaining after valid non-exempt QIT deposits; "
        "already-exempt income deposited into a QIT must be reported in "
        "medicaid_ltss_exempt_earned_income_deposited_to_qit or "
        "medicaid_ltss_exempt_unearned_income_deposited_to_qit (or excluded "
        "from QIT deposits) so it is never deducted twice."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=13",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        investment = max_(person("medicaid_ltss_interest_income", period), 0) + max_(
            person("medicaid_ltss_dividend_income", period), 0
        )
        countable_investment = max_(
            person("fl_medicaid_ltss_countable_interest_and_dividends", period), 0
        )
        exempt_investment = max_(investment - countable_investment, 0)
        other_excluded = max_(
            person("fl_medicaid_ltss_other_excluded_income", period), 0
        )
        remaining_unearned = max_(
            person("medicaid_ltss_qit_adjusted_unearned_income", period), 0
        )
        remaining_earned = max_(
            person("medicaid_ltss_qit_adjusted_earned_income", period), 0
        )
        investment_excluded = min_(exempt_investment, remaining_unearned)
        remaining_after_investment = remaining_earned + max_(
            remaining_unearned - investment_excluded, 0
        )
        other_applied = min_(other_excluded, remaining_after_investment)
        return where(
            state == state.possible_values.FL,
            investment_excluded + other_applied,
            0,
        )
