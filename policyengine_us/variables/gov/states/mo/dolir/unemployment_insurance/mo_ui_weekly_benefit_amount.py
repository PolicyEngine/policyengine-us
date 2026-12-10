from policyengine_us.model_api import *


class mo_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Missouri UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=288.038"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mo.dolir.unemployment_insurance.wba
        high_quarter_wages = person("mo_ui_high_quarter_wages", period)
        second_high_quarter_wages = person("mo_ui_second_high_quarter_wages", period)

        # Recover cent amounts before averaging and rounding the benefit down.
        high_quarter_cents = np.rint(high_quarter_wages.astype(np.float64) * 100)
        second_high_quarter_cents = np.rint(
            second_high_quarter_wages.astype(np.float64) * 100
        )
        average_wages = (high_quarter_cents + second_high_quarter_cents) / (2 * 100)
        # Candidate: us-mo:ui-weekly-benefit-rounding
        weekly_benefit = np.floor(p.rate * max_(average_wages, 0))
        return min_(weekly_benefit, p.max_amount)
