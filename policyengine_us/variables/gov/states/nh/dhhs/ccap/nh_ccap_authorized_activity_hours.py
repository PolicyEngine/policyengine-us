from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_activity_eligible import (
    activity_parents,
)


class nh_ccap_authorized_activity_hours(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire CCAP authorized activity hours per week"
    reference = "https://www.law.cornell.edu/regulations/new-hampshire/N-H-Admin-Code-SS-He-C-6910.07"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        parents = activity_parents(spm_unit, period)
        hours = person("weekly_hours_worked", period.this_year)
        return spm_unit.min(where(parents, hours, np.inf))
