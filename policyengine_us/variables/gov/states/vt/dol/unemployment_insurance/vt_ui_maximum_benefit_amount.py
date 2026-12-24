from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class vt_ui_maximum_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Vermont UI maximum benefit amount"
    unit = USD
    definition_period = YEAR
    reference = "https://legislature.vermont.gov/statutes/section/21/017/01340"
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dol.unemployment_insurance.mba
        wba = person("vt_ui_weekly_benefit_amount", period)
        bpw = person("vt_ui_base_period_wages", period)
        # Work in whole cents before taking a percentage and rounding down.
        wages_cents = whole_cents(bpw)
        wage_limit = np.round(wages_cents * p.base_period_wages_rate, 6) / 100
        return np.floor(min_(p.maximum_weeks * wba, wage_limit))
