from policyengine_us.model_api import *


class lifeline_federal_base_amount(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maximum federal base Lifeline support for the subscribed service"
    definition_period = MONTH
    unit = USD
    reference = "https://www.law.cornell.edu/cfr/text/47/54.403#a"

    # Until August 2012 the carrier could still use its prior tiered rate.
    # Supply its monthly amount directly for those historical months.
    def formula_2012_08(spm_unit, period, parameters):
        p = parameters(period).gov.fcc.lifeline
        service = spm_unit("lifeline_service_type", period.this_year)
        types = service.possible_values
        voice = (service == types.STANDALONE_VOICE) | (service == types.BUNDLED_VOICE)
        sole_provider = spm_unit.household(
            "lifeline_sole_provider_in_census_block", period.this_year
        )
        voice_supported = (not p.voice_only_requires_sole_provider) | sole_provider
        standalone_broadband = service == types.QUALIFYING_BROADBAND
        standard_supported = ~standalone_broadband | p.standalone_broadband_in_effect
        return where(
            voice,
            p.amount.voice_only * voice_supported,
            p.amount.standard * standard_supported,
        )
