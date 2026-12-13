from policyengine_us.model_api import *


class ky_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Kentucky UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/LAW/STATUTES/statute.aspx?id=53243"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ky.elc.unemployment_insurance.mba
        wba = person("ky_ui_weekly_benefit_amount", period)
        wages = person("ky_ui_base_period_wages", period)
        weeks = person("ky_ui_max_weeks", period)
        lesser_amount = min_(weeks * wba, p.base_period_wages_share * wages)
        return np.floor(max_(lesser_amount, p.minimum_wba_multiple * wba) + 0.5)
