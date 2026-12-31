from policyengine_us.model_api import *


class mn_ccap_at_redetermination(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "At Minnesota CCAP redetermination"
    documentation = (
        "Report renewal only for the month it occurs. If the family fails, "
        "set mn_ccap_enrolled to false starting the following month."
    )
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/cite/142E.03"

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(False)
