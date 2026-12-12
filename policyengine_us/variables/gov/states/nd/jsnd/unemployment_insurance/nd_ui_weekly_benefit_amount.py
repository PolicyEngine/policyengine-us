from policyengine_us.model_api import *


class nd_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "North Dakota UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/cencode/t52c06.pdf#page=7",
        "https://www.jobsnd.com/sites/default/files/documents/jsnd-documents/2026%20WBA%20Benefit%20Chart.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance.wba
        two_and_half_quarters = (
            person("nd_ui_high_quarter_wages", period)
            + person("nd_ui_second_high_quarter_wages", period)
            + person("nd_ui_third_high_quarter_wages", period) / 2
        )
        amount = np.floor(two_and_half_quarters / p.divisor)
        return min_(max_(amount, p.min_amount), p.max_amount)
