from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._need_standard import (
    need_standard,
)


class ms_tanf_need_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF need standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MS
    reference = (
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=887",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=969",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf.need_standard
        return need_standard(spm_unit("ms_tanf_assistance_unit_size", period), p)
