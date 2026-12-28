from policyengine_us.model_api import *


class or_medicaid_ltss_countable_interest_and_dividends(Variable):
    value_type = float
    entity = Person
    label = "Oregon Medicaid LTSS countable interest and dividends"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly interest and dividends included in the investment-income "
        "leaves that remain countable for Oregon OSIPM eligibility (such as "
        "interest earned on income-producing sales contracts or other assets "
        "not excluded under OAR 461-145-0030(4) or 461-145-0108(1)(a)). "
        "The default assumes reported interest and dividends arise from bank "
        "accounts, mutual funds, stocks, bonds, educational savings bonds, "
        "or certificates of deposit, which Oregon excludes from OSIPM income. "
        "This is a subset of gross investment receipts, not additional income."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0030",
        "https://www.oregon.gov/odhs/rules-policy/ssprules/ssp-31-2026.pdf#page=21",
    )
