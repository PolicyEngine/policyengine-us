from policyengine_us.model_api import *


class ri_ui_payable_weeks(Variable):
    value_type = float
    entity = Person
    label = "Rhode Island UI payable weeks"
    unit = "week"
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-9.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-14.htm",
    )
    defined_for = "ri_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance
        wba = person("ri_ui_weekly_benefit_amount", period)
        earnings = person("ri_ui_gross_weekly_earnings", period)
        # § 28-44-14(c) pays benefits only for weeks after a waiting week,
        # which needs earnings below the weekly benefit rate (§ 28-44-14(a)).
        waiting_week_served = earnings < wba
        weeks = where(
            waiting_week_served,
            max_(person("weeks_unemployed", period) - p.waiting_weeks, 0),
            0,
        )
        mba = person("ri_ui_maximum_benefit_amount", period)
        base = person("ri_ui_weekly_base_payable", period)
        # § 28-44-9 caps total benefit dollars, so payments stop once the
        # maximum benefit amount is used up; a final week paid only the rest
        # of that amount still counts as one. Divide whole cents as integers:
        # a float32 quotient can land just above a whole number of weeks
        # ($2,485 / $49.70) and add a week.
        mba_cents = np.round(np.asarray(mba, dtype=np.float64) * 100).astype(np.int64)
        base_cents = np.round(np.asarray(base, dtype=np.float64) * 100).astype(np.int64)
        weeks_to_exhaust = np.where(
            base_cents > 0, -(-mba_cents // np.maximum(base_cents, 1)), 0
        )
        return min_(weeks, weeks_to_exhaust)
