from policyengine_us.model_api import *


class va_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Virginia UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "va_ui_monetarily_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-602/",
        # PDF pages 41-58, 60-77
        "https://lis.blob.core.windows.net/files/1222686.PDF#page=41",
    )

    def formula_2026(person, period, parameters):
        high = person("va_ui_high_quarter_wages", period).astype(np.float64)
        second = person("va_ui_second_high_quarter_wages", period)
        two_quarter_wages = np.round(high + second, 2)
        claim_month = clip(person("va_ui_claim_effective_month", period), 1, 12)
        weekly_amount = np.zeros_like(two_quarter_wages)
        for month in np.unique(claim_month):
            in_month = claim_month == month
            effective = period.start.offset(int(month) - 1, MONTH)
            p = parameters(effective).gov.states.va.vec.unemployment_insurance
            wages_above_minimum = (
                two_quarter_wages[in_month] - p.eligibility.min_two_quarter_wages
            )
            # Column A includes the upper endpoint of each finite wage band.
            band = max_(np.ceil(wages_above_minimum / p.wba.wage_band_width) - 1, 0)
            weekly_amount[in_month] = min_(
                p.wba.min_amount + band * p.wba.amount_step, p.wba.max_amount
            )
        return weekly_amount
