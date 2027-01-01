from policyengine_us.model_api import *


class wv_ccap_family_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "West Virginia CCAP family size"
    definition_period = MONTH
    defined_for = StateCode.WV
    reference = (
        "https://bfa.wv.gov/media/6766/download?inline#page=29",
        "https://bfa.wv.gov/media/6766/download?inline#page=56",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        member = spm_unit.members("wv_ccap_family_member", period)
        return max_(1, size - spm_unit.sum(~member))
