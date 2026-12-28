from policyengine_us.model_api import *


class co_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Colorado UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = "https://olls.info/crs/crs2026-title-08.pdf#page=1325"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.co.cdle.unemployment_insurance
        july = parameters(
            period.start.offset(6, MONTH)
        ).gov.states.co.cdle.unemployment_insurance.wba
        claim_month = person("co_ui_claim_start_month", period)
        max_wba = where(
            claim_month >= 7, july.alternative_max_amount, p.wba.alternative_max_amount
        )
        wba = person("co_ui_weekly_benefit_amount", period)
        base_wages = person("co_ui_base_period_wages", period)
        high_quarter = person("co_ui_high_quarter_wages", period)
        second_high_quarter = person("co_ui_second_high_quarter_wages", period)
        # § 8-73-104(1): limit wage credits in each quarter to 26 times
        # the current statewide maximum WBA.
        # Candidate: us-co:quarterly-wage-credit-cap
        quarterly_credit_cap = p.mba.max_weeks * max_wba
        wage_credits = max_(
            base_wages
            - max_(high_quarter - quarterly_credit_cap, 0)
            - max_(second_high_quarter - quarterly_credit_cap, 0),
            0,
        )
        # Only the two largest quarters need to be checked: if a third
        # quarter exceeds the cap, three capped quarters already supply
        # enough credits that the 26-times-WBA cap necessarily binds.
        return min_(
            p.mba.max_weeks * wba, p.mba.base_period_wage_credits_share * wage_credits
        )
