from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import (
    counted_family_size,
)


class ky_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Family size for Kentucky CCAP"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=7"

    def formula(spm_unit, period, parameters):
        return counted_family_size(spm_unit, period)
