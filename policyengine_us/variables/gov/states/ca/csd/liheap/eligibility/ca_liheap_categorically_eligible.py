from policyengine_us.model_api import *


class ca_liheap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "California LIHEAP categorically income eligible"
    defined_for = StateCode.CA
    # PDF pages 6,217-218
    reference = "https://www.csd.ca.gov/Shared%20Documents/2026-Final-LIHEAP-State-Plan.pdf#page=6"

    def formula(spm_unit, period, parameters):
        receives_calworks = spm_unit("ca_calworks_receives_aid", period) & spm_unit(
            "takes_up_tanf_if_eligible", period
        )
        return (spm_unit("snap", period) > 0) | receives_calworks
