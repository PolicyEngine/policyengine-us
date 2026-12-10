from policyengine_us.model_api import *


class wa_birth_to_three_eceap_age_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Age-eligible for Washington Birth to Three ECEAP"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.578",
        "https://lawfilesext.leg.wa.gov/biennium/2023-24/Pdf/Bills/Session%20Laws/House/1945-S.SL.pdf#page=9",
    )

    def formula(person, period, parameters):
        age_months = person("wa_birth_to_three_eceap_age_months", period)
        p = parameters(period).gov.states.wa.dcyf.eceap.birth_to_three_eceap
        # Candidate: us-wa:eceap-2024-25-birth-to-three-age
        return age_months < p.age_limit * MONTHS_IN_YEAR
