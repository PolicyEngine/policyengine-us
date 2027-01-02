from policyengine_us.model_api import *


class va_ccsp_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "Virginia CCSP family size"
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56"

    def formula(spm_unit, period, parameters):
        member = spm_unit.members("va_ccsp_family_member", period)
        return where(
            spm_unit.any(~member),
            spm_unit.sum(member),
            spm_unit("spm_unit_size", period),
        )
