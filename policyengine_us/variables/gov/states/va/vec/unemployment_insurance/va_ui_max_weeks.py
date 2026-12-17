from policyengine_us.model_api import *


class va_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Virginia UI maximum regular benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = "va_ui_monetarily_eligible"
    reference = (
        "https://law.lis.virginia.gov/vacode/title60.2/chapter6/section60.2-607/",
        # PDF pages 41-58, 60-77
        "https://lis.blob.core.windows.net/files/1222686.PDF#page=41",
    )

    def formula_2026(person, period, parameters):
        weekly_amount = person("va_ui_weekly_benefit_amount", period)
        base_wages = person("va_ui_base_period_wages", period).astype(np.float64)
        base_wages = np.round(base_wages, 2)
        claim_month = clip(person("va_ui_claim_effective_month", period), 1, 12)
        max_weeks = np.zeros_like(claim_month)
        for month in np.unique(claim_month):
            in_month = claim_month == month
            effective = period.start.offset(int(month) - 1, MONTH)
            p = parameters(effective).gov.states.va.vec.unemployment_insurance
            min_weeks = p.mba.min_weeks
            max_additional_weeks = p.mba.max_weeks - min_weeks
            additional_weeks = np.arange(1, max_additional_weeks + 1)
            # Reconstruct the row's whole-dollar anchor from Column B.
            band = (weekly_amount[in_month] - p.wba.min_amount) / p.wba.amount_step
            anchor = p.eligibility.min_two_quarter_wages + band * p.wba.wage_band_width
            # Division C advances from one to twice the row anchor in equal
            # increments. Each higher duration starts one cent above the
            # corresponding whole-dollar boundary.
            factors = 1 + additional_weeks / max_additional_weeks
            thresholds = np.rint(anchor[:, None] * factors) + 0.01
            for row_anchor, weeks, threshold in p.duration.printed_thresholds:
                thresholds[anchor == row_anchor, weeks - min_weeks - 1] = threshold
            # Thresholds rise with duration, so the greatest one met marks the
            # cell. The January $390 row's 25-week cell prints 23,593.01; read
            # it as the 32,593.01 that Tables A, B and D print for that row.
            # Candidate: us-va:ui-january-2026-duration-misprint
            meets_threshold = base_wages[in_month, None] >= thresholds
            extra_weeks = np.max(where(meets_threshold, additional_weeks, 0), axis=1)
            # The first printed 12-week cell starts at $3,000.01, so
            # base-period wages of exactly $3,000.00 sit one cent below it;
            # the code gives them the table's 12-week minimum.
            max_weeks[in_month] = where(
                base_wages[in_month] >= p.eligibility.min_two_quarter_wages,
                min_weeks + extra_weeks,
                0,
            )
        return max_weeks
