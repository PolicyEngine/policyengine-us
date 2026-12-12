from policyengine_us.model_api import *


class broadband_cost_after_lifeline(Variable):
    value_type = float
    entity = SPMUnit
    label = "Broadband costs after Lifeline"
    documentation = "Broadband costs after Lifeline benefits"
    definition_period = YEAR
    unit = USD
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403"

    def formula(spm_unit, period, parameters):
        broadband = spm_unit("broadband_cost", period)
        lifeline = spm_unit("lifeline", period)
        service = spm_unit("lifeline_service_type", period)
        standalone_voice = service == service.possible_values.STANDALONE_VOICE
        return where(standalone_voice, broadband, max_(broadband - lifeline, 0))
