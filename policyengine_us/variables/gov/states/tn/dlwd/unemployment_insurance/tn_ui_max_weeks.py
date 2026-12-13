from policyengine_us.model_api import *


class tn_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Tennessee UI maximum number of weeks of regular benefits"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.TN
    reference = (
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=292",
        "https://www.tn.gov/workforce/unemployment/apply-for-benefits.html",
    )

    def formula_2026(person, period, parameters):
        # § 50-7-301(d)(2), (4): 12–20 weeks based on the department's
        # biannual rate determination, fixed for the claimant's benefit year.
        # The statute does not prescribe exact measurement/effective dates;
        # use the verified 2026 half-year proxies (both in the 12-week tier).
        p = parameters(period).gov.states.tn.dlwd.unemployment_insurance.duration
        second_half = parameters(period.start.offset(6, "month"))
        second_half_rate = second_half.gov.states.tn.dlwd.unemployment_insurance.duration.state_unemployment_rate
        start_month = person("tn_ui_claim_start_month", period)
        rate = where(start_month >= 7, second_half_rate, p.state_unemployment_rate)
        return p.weeks_by_unemployment_rate.calc(rate)
