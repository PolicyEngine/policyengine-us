from policyengine_us.model_api import *


class ak_ui_monetarily_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Alaska UI monetary eligibility"
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = (
        "https://web.archive.org/web/20260115235544id_/https://codes.findlaw.com/ak/title-23-labor-and-workers-compensation/ak-st-sect-23-20-350/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        wages = person("ak_ui_base_period_wages", period)
        adjusted = person("ak_ui_adjusted_base_period_wages", period)
        quarters = person("ak_ui_quarters_with_wages", period)
        return (
            (wages >= p.min_base_period_wages)
            & (quarters >= p.min_quarters)
            & (adjusted >= p.min_base_period_wages)
        )
