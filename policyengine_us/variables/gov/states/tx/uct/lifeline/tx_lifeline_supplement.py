from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


class tx_lifeline_supplement(Variable):
    value_type = float
    entity = SPMUnit
    label = "Texas Lifeline supplement amount"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = "https://www.puc.texas.gov/agency/rulesnlaws/subrules/telecom/26.412/26.412.pdf#page=3"

    def formula(spm_unit, period, parameters):
        # 16 TAC § 26.412(f)(1)(C): the state discount is for eligible
        # Lifeline customers, before the combined discount's service cost cap.
        supplement = parameters(period).gov.states.tx.uct.lifeline.supplement
        if period.start.year < FIRST_MODELED_YEAR:
            # The amount starts in 2014. The CHIP limit and other parameters of
            # the eligibility test start in 2015, so 2014 has no test.
            return supplement
        return spm_unit("tx_lifeline_eligible", period.this_year) * supplement
