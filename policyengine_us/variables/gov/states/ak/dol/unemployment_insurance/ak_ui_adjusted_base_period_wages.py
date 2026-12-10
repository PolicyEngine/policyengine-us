from policyengine_us.model_api import *


class ak_ui_adjusted_base_period_wages(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI adjusted base-period wages"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = (
        "https://web.archive.org/web/20260115235544id_/https://codes.findlaw.com/ak/title-23-labor-and-workers-compensation/ak-st-sect-23-20-350/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.eligibility
        wages = person("ak_ui_base_period_wages", period)
        high = person("ak_ui_high_quarter_wages", period)
        concentrated = high >= p.high_quarter_concentration * wages
        return where(concentrated, (wages - high) * 10, wages)
