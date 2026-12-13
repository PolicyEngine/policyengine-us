from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf._tanf_history import (
    current_tanf_enrollment,
)


class de_tanf_zero_grant_recipient(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Enrolled Delaware TANF recipient with no issued grant"
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/2000.pdf#page=7"
    defined_for = "de_tanf_eligible"

    def formula(spm_unit, period, parameters):
        return current_tanf_enrollment(spm_unit, period) & (
            spm_unit("de_tanf", period) == 0
        )
