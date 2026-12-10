from policyengine_us.model_api import *


class or_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Oregon Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html"

    def formula(person, period, parameters):
        p = getattr(parameters(period).gov.states, "or").oed.unemployment_insurance
        bpw = person("or_ui_base_period_wages", period)
        hqw = person("or_ui_high_quarter_wages", period)
        hours = person("or_ui_base_period_hours", period)
        wage_route = (bpw >= p.eligibility.min_base_period_wages) & (
            bpw >= p.eligibility.high_quarter_wages_multiplier * hqw
        )
        hours_route = hours >= p.eligibility.min_base_period_hours
        prior_benefits = person(
            "or_ui_received_preceding_benefit_year_benefits", period
        )
        subsequent_wages = person("or_ui_post_preceding_benefit_year_wages", period)
        # ORS 657.150(2)(a)(B) applies only when benefits were paid in the
        # preceding benefit year. Its WBA multiple uses the current claim WBA.
        wba = person("or_ui_weekly_benefit_amount", period)
        requalified = (~prior_benefits) | (
            subsequent_wages >= p.eligibility.requalification_wba_multiplier * wba
        )
        return (wage_route | hours_route) & requalified
