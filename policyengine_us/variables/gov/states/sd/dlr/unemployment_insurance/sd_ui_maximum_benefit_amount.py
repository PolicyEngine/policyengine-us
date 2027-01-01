from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dlr.unemployment_insurance._wages_used import (
    wages_used,
)


class sd_ui_maximum_benefit_amount(Variable):
    documentation = """
    The most the claim can pay: one third of base-period wages or, if less, 26
    times the weekly benefit amount, with any fraction of a dollar dropped
    (SDCL § 61-6-8).

    A claimant who falls short of sd_ui_meets_requalifying_test can lose wages
    (§ 61-6-36), so that claim uses sd_ui_base_period_wages_after_removal
    and the weekly benefit amount those wages give.
    """

    value_type = float
    entity = Person
    label = "South Dakota UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/api/Statutes/61-6-8.html",
        "https://sdlegislature.gov/api/Statutes/61-6-36.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dlr.unemployment_insurance.mba
        base_period_wages = wages_used(person, period, "sd_ui_base_period_wages")
        wba = person("sd_ui_weekly_benefit_amount", period)
        # Rounding to a billionth of a dollar only makes up for the decimals of one-third.
        wage_limit = np.round(p.base_period_wages_share * base_period_wages, 9)
        return np.floor(min_(wage_limit, p.max_weeks * wba))
