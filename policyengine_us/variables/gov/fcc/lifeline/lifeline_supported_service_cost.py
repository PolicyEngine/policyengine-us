from policyengine_us.model_api import *


class lifeline_supported_service_cost(Variable):
    value_type = float
    entity = SPMUnit
    label = "Monthly charge for the service subscribed to under Lifeline"
    documentation = (
        "Supply the eligible service charge for months with different bills. "
        "Otherwise the model spreads annual spending on the subscribed service "
        "evenly over the year. Bundles include the phone and broadband charges."
    )
    definition_period = MONTH
    unit = USD
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403#b_1"

    def formula(spm_unit, period, parameters):
        service = spm_unit("lifeline_service_type", period.this_year)
        types = service.possible_values
        phone = spm_unit("phone_cost", period)
        broadband = spm_unit("broadband_cost", period)
        return select(
            [service == types.STANDALONE_VOICE, service == types.QUALIFYING_BROADBAND],
            [phone, broadband],
            default=phone + broadband,
        )
