from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.dws.unemployment_insurance._calculated_weekly_amount import (
    nm_ui_calculated_weekly_amount,
)


class nm_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for New Mexico Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NM
    reference = (
        # PDF pages 8, 15
        "https://nmonesource.com/nmos/nmsa/en/4425/1/document.do#page=8",
        "https://oui.doleta.gov/unemploy/content/sigpros/2020-2029/July2026.pdf#page=4",
        "https://www.dws.nm.gov/UI-Tax-Information",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.dws.unemployment_insurance
        quarters = person("nm_ui_quarters_with_wages", period)
        has_wage_quarters = quarters >= p.eligibility.quarters_with_wages
        high_quarter_wages = person("nm_ui_high_quarter_wages", period)
        computed_wba = nm_ui_calculated_weekly_amount(high_quarter_wages, p.wba)
        # NMSA § 51-1-4(B)(1): "No benefit as so computed may be less than"
        # the minimum. DWS reads the minimum as a bar to eligibility: it pairs
        # each year's minimum WBA with a minimum qualifying wage equal to the
        # minimum x 13 / 53.5% ($2,818.70 of high-quarter wages for 2026).
        meets_minimum_wba = computed_wba >= p.wba.min_amount
        return has_wage_quarters & meets_minimum_wba
