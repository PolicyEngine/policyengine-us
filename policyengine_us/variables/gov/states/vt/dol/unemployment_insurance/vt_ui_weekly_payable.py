from policyengine_us.model_api import *


class vt_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "Vermont UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://legislature.vermont.gov/statutes/section/21/017/01301",
        "https://legislature.vermont.gov/statutes/section/21/017/01338a",
        "https://legislature.vermont.gov/statutes/section/21/017/01339",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dol.unemployment_insurance.partial
        wba = person("vt_ui_weekly_benefit_amount", period)
        earnings = person("vt_ui_gross_weekly_earnings", period)
        # The 2026 handbook implements the statute by disregarding half of gross wages.
        countable_earnings = np.floor(earnings * (1 - p.disregard_rate))
        return np.floor(max_(wba - countable_earnings, 0))
