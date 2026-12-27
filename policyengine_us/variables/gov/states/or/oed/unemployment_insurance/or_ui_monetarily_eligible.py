from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    nearest_cents,
    reaches_multiple,
    whole_cents,
)


class or_ui_monetarily_eligible(Variable):
    """Monetary eligibility for Oregon Unemployment Insurance.

    Both routes require a positive high quarter no larger than the total
    wages for the same base year. The inputs do not specify its length.
    ORS 657.170(2) measures the workers' compensation extension from the
    injury quarter. Under OAR 471-030-0023(2), the three-year filing period
    can start later, when temporary total disability begins. The filing
    period therefore supplies no fixed upper bound on the quarter count.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Oregon Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors657.html",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=240671",
    )

    def formula(person, period, parameters):
        p = getattr(parameters(period).gov.states, "or").oed.unemployment_insurance
        bpw = person("or_ui_base_period_wages", period)
        hqw = person("or_ui_high_quarter_wages", period)
        hours = person("or_ui_base_period_hours", period)
        wage_route = (bpw >= p.eligibility.min_base_period_wages) & reaches_multiple(
            whole_cents(bpw),
            p.eligibility.high_quarter_wages_multiplier,
            whole_cents(hqw),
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
        # Only compare the two wage inputs. A fixed multiple of the high
        # quarter can exclude a valid extended base year.
        high_cents = nearest_cents(hqw)
        wage_record_fits = (high_cents > 0) & (high_cents <= nearest_cents(bpw))
        return wage_record_fits & (wage_route | hours_route) & requalified
