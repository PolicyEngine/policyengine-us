from policyengine_us.model_api import *


class ok_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.wba
        wages_cents = np.round(
            person("ok_ui_high_quarter_taxable_wages", period) * 100
        ).astype(int)
        # 40 O.S. 2-102 and 2-104: divide, then round down once to dollars.
        unbounded = (wages_cents // p.divisor) // 100
        return min_(max_(unbounded, p.min_amount), p.max_amount)
