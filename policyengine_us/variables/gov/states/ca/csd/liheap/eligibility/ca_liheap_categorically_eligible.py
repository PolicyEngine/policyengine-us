from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.ca_calworks_receives_aid import (
    receives_calworks_aid,
)


class ca_liheap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "California LIHEAP categorically income eligible"
    defined_for = StateCode.CA
    # PDF pages 6,217-218
    reference = "https://www.csd.ca.gov/Shared%20Documents/2026-Final-LIHEAP-State-Plan.pdf#page=6"

    def formula(spm_unit, period, parameters):
        # A withheld grant still counts as aid.
        receives_calworks = receives_calworks_aid(spm_unit, period, "tanf", parameters)
        return (spm_unit("snap", period) > 0) | receives_calworks
