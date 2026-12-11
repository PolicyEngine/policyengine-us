from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import (
    ui_wage_record_fits,
)


class or_ui_monetarily_eligible(Variable):
    """Monetary eligibility for Oregon Unemployment Insurance.

    The formula also rejects wage inputs that no real base year could produce:
    base-period wages and high-quarter wages must meet the necessary conditions
    listed in the _ui_wage_records module docstring, for a base year of up to
    16 quarters. ORS 657.170(1) can extend a base year by four quarters, and
    657.170(2) back to four quarters before an injury that began up to three
    years before the claim. This is an input-consistency check, not a statutory
    test. High-quarter wages left at zero make the claimant ineligible on
    either route.
    """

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
        # ORS 657.170(2) can extend the base year back to four quarters before
        # an injury that began up to three years (12 quarters) before the
        # claim, so a real base year can span up to 16 quarters.
        wage_record_fits = ui_wage_record_fits(bpw, hqw, max_base_period_quarters=16)
        return wage_record_fits & (wage_route | hours_route) & requalified
