from policyengine_us.model_api import *


class ma_eaedc_care_recipient_assets_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Massachusetts EAEDC care recipient asset test"
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/files/documents/2018/02/26/704.pdf#page=62",
        "https://malegislature.gov/Laws/SessionLaws/Acts/2021/Chapter71",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.assets
        return (
            person("ma_eaedc_care_recipient_countable_assets", period)
            <= p.disabled_limit
        )

    def formula_2021_07_01(person, period, parameters):
        return person.filled_array(True)
