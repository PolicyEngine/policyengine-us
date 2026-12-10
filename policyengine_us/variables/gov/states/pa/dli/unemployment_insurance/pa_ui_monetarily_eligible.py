from policyengine_us.model_api import *


class pa_ui_monetarily_eligible(Variable):
    """Monetary eligibility under 43 P.S. §§ 801(a) and 804(c)."""

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Pennsylvania UI"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=119",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        bp = max_(person("pa_ui_base_period_wages", period), 0)
        hq = np.floor(max_(person("pa_ui_high_quarter_wages", period), 0) + 0.5)
        wba = person("pa_ui_weekly_benefit_amount", period)
        line = max_(np.floor((hq - p.wba.first_high_quarter) / p.wba.bracket), 0)
        qualifying = np.ceil(
            (p.wba.first_high_quarter + line * p.wba.bracket + p.wba.bracket - 1)
            / p.eligibility.qualifying_wage_share
        )
        return (
            (wba >= p.wba.min_amount)
            & (bp >= qualifying)
            & ((bp - hq) >= p.eligibility.outside_high_quarter_share * bp)
            & (person("pa_ui_credit_weeks", period) >= p.eligibility.min_credit_weeks)
        )
