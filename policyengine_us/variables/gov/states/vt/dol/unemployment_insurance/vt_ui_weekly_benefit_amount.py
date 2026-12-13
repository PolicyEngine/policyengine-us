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
        "https://legislature.vermont.gov/Documents/2022/Docs/ACTS/ACT183/ACT183%20As%20Enacted.pdf#page=98",
        "https://legislature.vermont.gov/Documents/2026/Docs/ACTS/ACT040/ACT040%20As%20Enacted.pdf#page=13",
    )
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dol.unemployment_insurance.wba
        two_high_quarters = person("vt_ui_high_quarter_wages", period) + person(
            "vt_ui_second_high_quarter_wages", period
        )
        # 21 V.S.A. § 1301(22) rounds a weekly payment down to a full dollar.
        # Act 183 Sec. 52d or 52e adds $25 for benefit weeks beginning after
        # July 1, 2026 (Act 40 Sec. 21a); DOL's calculation page omits it.
        # Candidate: us-vt:ui-weekly-benefit-25-dollar-addition
        return min_(
            np.floor(two_high_quarters / p.divisor + p.additional_amount),
            p.maximum,
        )
