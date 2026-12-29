from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
)


class dc_ccsp_qualified_activity_or_need_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Child Care Subsidy Program (CCSP) due to qualified activity or need"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("dc_ccsp_child_activity_or_need", period))


class dc_ccsp_child_activity_or_need(Variable):
    value_type = bool
    entity = Person
    label = "Qualified activity or need for DC child care subsidies"
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        qualified_activity_eligible = child_rule(
            person,
            period,
            "dc_ccsp_qualified_activity_eligible",
            "dc_ccsp_child_activity",
        )
        qualified_need_eligible = child_rule(
            person, period, "dc_ccsp_qualified_need_eligible", "dc_ccsp_child_need"
        )
        return qualified_activity_eligible | qualified_need_eligible
