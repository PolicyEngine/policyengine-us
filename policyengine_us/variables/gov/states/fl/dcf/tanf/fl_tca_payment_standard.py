from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    payment_standard,
    teen_parent_has_own_group,
    with_linked_families,
)


class fl_tca_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida TCA payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=29",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-4-220",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        size = spm_unit("fl_tca_assistance_group_size", period)
        families = with_linked_families(spm_unit, period, parameters)
        teen_parent = families.any(teen_parent_has_own_group(families.members, period))
        return payment_standard(families, period, parameters, size, teen_parent)
