from policyengine_us.model_api import *


class me_tanf_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Demographically eligible for Maine TANF"
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        return spm_unit("is_demographic_tanf_eligible", period)

    def formula_1997_06_12(spm_unit, period, parameters):
        has_child = spm_unit("me_tanf_has_eligible_child", period)
        pregnancy = spm_unit.members("me_tanf_pregnancy_due_date_eligible", period)
        return has_child | spm_unit.any(pregnancy)
