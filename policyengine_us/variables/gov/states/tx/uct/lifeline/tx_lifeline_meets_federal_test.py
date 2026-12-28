from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class tx_lifeline_meets_federal_test(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets the federal Lifeline test in Texas"
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = "https://www.ecfr.gov/current/title-47/section-54.409"

    def formula(spm_unit, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            # The income and program tests need parameters available from 2015.
            return False
        limit = np.float32(parameters(period).gov.fcc.lifeline.fpg_limit)
        return spm_unit("is_lifeline_categorically_eligible", period) | (
            spm_unit("fcc_fpg_ratio", period) <= limit
        )
