from policyengine_us.model_api import *


class wi_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Wisconsin Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # PDF pages 14, 23
        "https://docs.legis.wisconsin.gov/statutes/statutes/108.pdf#page=14",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.dwd.unemployment_insurance.eligibility
        weekly_rate = person("wi_ui_weekly_benefit_amount", period)
        base_period_wages = person("wi_ui_base_period_wages", period)
        high_quarter_wages = person("wi_ui_high_quarter_wages", period)
        prior_weekly_rate = person("wi_ui_prior_weekly_benefit_amount", period)
        wages_since_prior_year = person(
            "wi_ui_wages_since_prior_benefit_year_began", period
        )

        meets_total_wages = (
            base_period_wages >= p.base_period_wages_multiplier * weekly_rate
        )
        # Sufficient wages outside the high quarter also establish wages in at
        # least two quarters for claimants meeting the minimum weekly rate.
        # Subtract in integer cents to preserve exact threshold comparisons.
        base_period_cents = np.rint(base_period_wages.astype(np.float64) * 100)
        high_quarter_cents = np.rint(high_quarter_wages.astype(np.float64) * 100)
        meets_outside_high_quarter = (
            base_period_cents - high_quarter_cents
            >= p.outside_high_quarter_wages_multiplier * weekly_rate * 100
        )
        meets_repeat_claim_wages = (prior_weekly_rate == 0) | (
            wages_since_prior_year
            >= p.repeat_claim_wages_multiplier * prior_weekly_rate
        )
        return (
            (weekly_rate > 0)
            & meets_total_wages
            & meets_outside_high_quarter
            & meets_repeat_claim_wages
        )
