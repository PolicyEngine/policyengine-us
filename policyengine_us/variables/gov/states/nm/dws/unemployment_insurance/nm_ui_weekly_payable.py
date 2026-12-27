from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


class nm_ui_weekly_payable(Variable):
    value_type = float
    entity = Person
    label = "New Mexico UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nm_ui_monetarily_eligible"
    reference = (
        # PDF pages 8-10, 114
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        # PDF pages 272, 278
        "https://nmonesource.com/nmos/nmac/en/18046/1/document.do#page=272",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance.partial
        wba = person("nm_ui_weekly_benefit_amount", period)
        earnings = max_(person("nm_ui_gross_weekly_earnings", period), 0)
        # Work in whole cents before rounding down.
        wba_cents = whole_cents(wba)
        earnings_cents = whole_cents(earnings)
        disregard_cents = np.round(p.disregard_rate * wba_cents, 6)
        reduction_cents = max_(earnings_cents - disregard_cents, 0)
        # NMSA § 51-1-4(F) rounds the Subsection (B)(2) benefit down to the
        # next whole dollar.
        partial_base_benefit = np.floor(max_(wba - reduction_cents / 100, 0))
        allowance = person("nm_ui_dependent_allowance", period)
        # 11.3.300.309 A and 11.3.300.313 B NMAC count a week as a week of
        # unemployment only when earnings fall below the WBA, and § 51-1-4(C)
        # pays the allowance only for a week of unemployment.
        return where(earnings_cents < wba_cents, partial_base_benefit + allowance, 0)
