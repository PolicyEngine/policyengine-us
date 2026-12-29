from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import family_index


class ky_ccap_family_index(Variable):
    value_type = int
    default_value = -1
    entity = Person
    label = "SPM unit index for the Kentucky CCAP family"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1"

    def formula(person, period, parameters):
        return family_index(person, period)
