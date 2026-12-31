from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class va_ccsp_fpg(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.VA
    label = "Federal poverty guideline for the Virginia CCSP family"
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56"

    def formula(spm_unit, period, parameters):
        member = spm_unit.members("va_ccsp_family_member", period)
        size = spm_unit("va_ccsp_family_size", period)
        state_group = spm_unit.household("state_group_str", period)
        return where(
            spm_unit.any(~member),
            fpg(size, state_group, period, parameters),
            spm_unit("spm_unit_fpg", period),
        )
