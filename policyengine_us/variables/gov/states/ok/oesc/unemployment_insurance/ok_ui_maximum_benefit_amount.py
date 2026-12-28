from policyengine_us.model_api import *


class ok_ui_maximum_benefit_amount(Variable):
    """Total Oklahoma UI benefits payable in a benefit year under 40 O.S.
    2-106: the lesser of the maximum weeks times the weekly benefit amount
    (2-106(1)(c) and 1-231), the conditional-factor share of the state's
    average annual wage (2-106(2)), and the conditional-factor share of
    base-period wages for insured work (2-106(3)), rounded down to the
    dollar under 2-102.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ok_ui_monetarily_eligible"
    reference = (
        # PDF pages 53-54, 57-58
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=53",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.mba
        wba_limit = person("ok_ui_max_weeks", period) * person(
            "ok_ui_weekly_benefit_amount", period
        )
        wage_limit_cents = (
            np.round(person("ok_ui_base_period_wages", period) * 100).astype(int)
            * p.base_period_wage_percentage
        )
        # 40 O.S. 2-102: round the share of base-period wages down to the dollar.
        wage_limit = wage_limit_cents // 100
        return min_(min_(wba_limit, p.average_annual_wage_cap), wage_limit)
