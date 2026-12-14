from policyengine_us.model_api import *


class tn_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Tennessee UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.TN
    reference = (
        # PDF pages 285-291
        "https://www.capitol.tn.gov/Archives/Joint/publications/TNCodeBills/2025/TNCodeBill_Volume2_2025.pdf#page=285",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.tn.dlwd.unemployment_insurance.wba
        high_quarter = person("tn_ui_high_quarter_wages", period)
        second_high_quarter = person("tn_ui_second_high_quarter_wages", period)
        average_wages = (high_quarter + second_high_quarter) / 2
        # Section 50-7-301(b)'s table increases WBA by $1 per $26 band.
        # From December 1, 2023, the two tiers have different increases:
        # at $4,420 the WBA is $194; at $4,420.01 it is $220.
        bands_above_minimum = np.ceil(average_wages / p.band_width) - np.ceil(
            p.min_average_wages / p.band_width
        )
        supplement = (
            average_wages > p.higher_wages_threshold
        ) * p.higher_wages_supplement
        amount = p.min_amount + bands_above_minimum + supplement
        return where(
            average_wages >= p.min_average_wages,
            min_(amount, p.max_amount),
            0,
        )
