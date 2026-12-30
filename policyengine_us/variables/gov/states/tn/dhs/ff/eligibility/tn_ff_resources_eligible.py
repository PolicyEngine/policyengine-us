from policyengine_us.model_api import *


class tn_ff_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Tennessee Families First resources eligible"
    definition_period = MONTH
    reference = "https://publications.tnsosfiles.com/rules/1240/1240-01/1240-01-50.20081124.pdf#page=1"
    defined_for = StateCode.TN

    def formula_2008_11_01(spm_unit, period, parameters):
        countable_resources = spm_unit("tn_ff_countable_resources", period)
        p = parameters(period).gov.states.tn.dhs.ff.resources
        return np.round(countable_resources.astype(np.float64), 2) <= p.limit
