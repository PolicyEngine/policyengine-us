from policyengine_us.model_api import *


class wi_cts_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin CTS individual gross countable income"
    definition_period = MONTH
    unit = USD
    # PDF pages 30-31
    reference = "https://www.dhs.wisconsin.gov/publications/p23131-25-01.pdf#page=30"
    documentation = "All child support is excluded. Income sources outside the SSI cash-income sources are not counted. SSI recipients are excluded from the filing unit."

    def formula(person, period, parameters):
        # Wis. Stat. 49.19(4)(es) counts "all earned and unearned income", so
        # interest and dividends stay in, although SSI excludes them.
        return person("wi_cts_gross_earned_income", period) + max_(
            person("ssi_gross_unearned_income", period)
            - person("ssi_child_support_income", period),
            0,
        )
