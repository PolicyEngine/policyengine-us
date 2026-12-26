from policyengine_us.model_api import *


class il_ccap_homeless(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP family experiencing homelessness"
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=145161"
    documentation = (
        "Includes emergency shelter residents and families sharing housing "
        "because of housing loss. Supply family status for the service month "
        "when the household estimate does not apply."
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.household("is_homeless", period.this_year)
