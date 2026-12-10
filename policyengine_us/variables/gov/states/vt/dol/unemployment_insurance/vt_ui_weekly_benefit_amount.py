from policyengine_us.model_api import *


class vt_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Vermont UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.vermont.gov/statutes/section/21/017/01301",
        "https://legislature.vermont.gov/statutes/section/21/017/01338",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dol.unemployment_insurance.wba
        two_high_quarters = person("vt_ui_high_quarter_wages", period) + person(
            "vt_ui_second_high_quarter_wages", period
        )
        # 21 V.S.A. § 1301(22) rounds a weekly payment down to a full dollar.
        return min_(np.floor(two_high_quarters / p.divisor), p.maximum)
