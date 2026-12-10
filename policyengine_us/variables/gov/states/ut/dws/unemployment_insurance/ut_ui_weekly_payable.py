from policyengine_us.model_api import *


class ut_ui_weekly_payable(Variable):
    """Partial weekly payment under Utah Code § 35A-4-401(3)."""

    value_type = float
    entity = Person
    label = "Utah UI weekly payable benefit"
    unit = USD
    definition_period = YEAR
    defined_for = "ut_ui_monetarily_eligible"
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter4/C35A-4-S401_1800010118000101.html",
        "https://www.law.cornell.edu/regulations/utah/Utah-Admin-Code-R994-401-301",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dws.unemployment_insurance.partial
        wba = person("ut_ui_weekly_benefit_amount", period)
        earnings = max_(person("ut_ui_gross_weekly_earnings", period), 0)
        reduced = np.floor(
            max_(wba - max_(earnings - p.disregard_rate / 100 * wba, 0), 0)
        )
        return where(earnings < wba, reduced, 0)
