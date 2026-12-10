from policyengine_us.model_api import *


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
        eligible = spm_unit("is_lifeline_eligible", period.this_year)
        return eligible * parameters(period).gov.states.tx.uct.lifeline.supplement
