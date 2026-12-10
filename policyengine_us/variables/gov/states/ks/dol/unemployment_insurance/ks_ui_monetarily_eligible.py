from policyengine_us.model_api import *


class ks_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Monetarily eligible for Kansas Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.KS
    reference = "https://www.ksrevisor.gov/statutes/chapters/ch44/044_007_0005.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ks.dol.unemployment_insurance.eligibility
        wba = person("ks_ui_weekly_benefit_amount", period)
        bpw = person("ks_ui_base_period_wages", period)
        quarters = person("ks_ui_quarters_with_wages", period)
        return (bpw >= p.wba_multiplier * wba) & (quarters >= p.quarters_with_wages)
