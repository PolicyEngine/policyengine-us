from policyengine_us.model_api import *


class ga_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia Medicaid LTSS modeled income exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Excludes monthly interest and dividends earned on countable "
        "resources (checking/savings accounts, CDs, stocks, mutual funds) "
        "from Georgia ABD Medicaid LA-D countable income under Georgia DHS "
        "Medicaid Policy Manual Sections 2499 and 2504, less any countable "
        "interest/dividends reported in "
        "ga_medicaid_ltss_countable_interest_and_dividends. Capped at "
        "unearned income remaining after valid non-exempt QIT deposits; any "
        "exempt investment income included in QIT deposits must be reported "
        "in medicaid_ltss_exempt_unearned_income_deposited_to_qit so it is "
        "not deducted twice."
    )
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2504/",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        investment = max_(person("medicaid_ltss_interest_income", period), 0) + max_(
            person("medicaid_ltss_dividend_income", period), 0
        )
        countable = max_(
            person("ga_medicaid_ltss_countable_interest_and_dividends", period), 0
        )
        exempt_investment = max_(investment - countable, 0)
        remaining = max_(
            person("medicaid_ltss_qit_adjusted_unearned_income", period), 0
        )
        return where(
            state == state.possible_values.GA,
            min_(exempt_investment, remaining),
            0,
        )
