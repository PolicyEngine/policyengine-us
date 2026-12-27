from policyengine_us.model_api import *


class mo_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Missouri UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MO
    reference = (
        "https://www.revisor.mo.gov/main/OneSection.aspx?bid=33834&section=288.060",
        "https://labor.mo.gov/sites/labor/files/media/pdf/2026/03/M-INF-170-11-AI_0.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance.mba
        weekly_benefit = person("mo_ui_weekly_benefit_amount", period)
        high_quarter = max_(person("mo_ui_high_quarter_wages", period), 0)
        second_quarter = max_(person("mo_ui_second_high_quarter_wages", period), 0)
        remaining_wages = max_(
            person("mo_ui_base_period_wages", period) - high_quarter - second_quarter,
            0,
        )

        # RSMo § 288.060.4 caps each quarter's wage credits at 26 times WBA.
        # If either lower quarter reaches that cap, the two highest quarters
        # already supply 52 times WBA. Only 8 more are needed for the
        # one-third wage credit amount to reach the 20-times-WBA benefit cap.
        quarterly_cap = weekly_benefit * p.quarterly_wage_credit_weeks
        wage_credits = (
            min_(high_quarter, quarterly_cap)
            + min_(second_quarter, quarterly_cap)
            + remaining_wages
        )
        return min_(
            weekly_benefit * p.max_weeks,
            wage_credits * p.base_period_wage_credits_share,
        )
