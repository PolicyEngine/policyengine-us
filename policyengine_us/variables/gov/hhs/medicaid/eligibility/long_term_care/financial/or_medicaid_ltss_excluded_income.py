from policyengine_us.model_api import *


class or_medicaid_ltss_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Oregon Medicaid LTSS modeled income exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Excludes monthly interest and dividends earned on bank accounts "
        "(OAR 461-145-0030(4)) and on mutual funds, stocks, bonds, "
        "educational savings bonds, and certificates of deposit "
        "(OAR 461-145-0108(1)(a)) from Oregon OSIPM institutional countable "
        "income, less any countable investment income reported in "
        "or_medicaid_ltss_countable_interest_and_dividends. Capped at unearned "
        "income remaining after valid non-exempt QIT deposits; any exempt "
        "investment income included in QIT deposits must be reported in "
        "medicaid_ltss_exempt_unearned_income_deposited_to_qit to avoid "
        "double deduction."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0030",
        "https://www.oregon.gov/odhs/rules-policy/ssprules/ssp-31-2026.pdf#page=21",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        investment = max_(person("medicaid_ltss_interest_income", period), 0) + max_(
            person("medicaid_ltss_dividend_income", period), 0
        )
        countable = max_(
            person("or_medicaid_ltss_countable_interest_and_dividends", period), 0
        )
        exempt_investment = max_(investment - countable, 0)
        remaining = max_(
            person("medicaid_ltss_qit_adjusted_unearned_income", period), 0
        )
        return where(
            state == state.possible_values.OR,
            min_(exempt_investment, remaining),
            0,
        )
