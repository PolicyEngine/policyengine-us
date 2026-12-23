from datetime import date, timedelta

from policyengine_us.model_api import *


class wa_ui_weekly_benefit_amount(Variable):
    """Weekly benefit before earnings reductions, rounded down to whole dollars."""

    value_type = float
    entity = Person
    label = "Washington UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=50.20.120",
        "https://app.leg.wa.gov/wac/default.aspx?cite=192-100-035",
        "https://esd.wa.gov/get-financial-help/unemployment-benefits/understand-your-claim-benefit-estimate",
    )

    def formula_2026(person, period, parameters):
        p = parameters(period).gov.states.wa.esd.unemployment_insurance.wba
        claim_day = person("wa_ui_claim_effective_day", period)

        # RCW 50.20.120(3) updates the limits for benefit years beginning after
        # June 30. Under WAC 192-100-035 a benefit year starts on a Sunday.
        july_first = date(period.start.year, 7, 1)
        first_july_sunday = july_first + timedelta(days=(6 - july_first.weekday()) % 7)
        july_parameters = parameters(first_july_sunday.isoformat())
        july_wba = july_parameters.gov.states.wa.esd.unemployment_insurance.wba
        state_weekly_wage = where(
            claim_day >= first_july_sunday.timetuple().tm_yday,
            july_wba.state_average_weekly_wage,
            p.state_average_weekly_wage,
        )

        high_quarter_wages = person("wa_ui_high_quarter_wages", period)
        second_high_quarter_wages = person("wa_ui_second_high_quarter_wages", period)
        # Wages are held in single precision, so go back to whole cents before
        # taking a percentage and rounding down.
        two_quarters_cents = np.round(
            high_quarter_wages.astype(np.float64) * 100
        ) + np.round(second_high_quarter_wages.astype(np.float64) * 100)
        average_quarterly_wages = two_quarters_cents / 200
        claimant_weekly_wage = average_quarterly_wages * 4 / WEEKS_IN_YEAR
        weekly_benefit = np.round(two_quarters_cents * p.quarterly_wage_rate, 6) / 200
        minimum = state_weekly_wage * p.state_average_weekly_wage_min_rate
        maximum = max_(
            p.maximum_floor, state_weekly_wage * p.state_average_weekly_wage_max_rate
        )
        bounded_benefit = clip(weekly_benefit, minimum, maximum)
        return np.floor(min_(bounded_benefit, claimant_weekly_wage))
