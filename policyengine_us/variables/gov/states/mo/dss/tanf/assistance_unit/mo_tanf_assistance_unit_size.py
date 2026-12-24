from policyengine_us.model_api import *


class mo_tanf_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Missouri TANF assistance unit size"
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
    )
    defined_for = StateCode.MO

    def formula(spm_unit, period, parameters):
        # A member who fails the citizenship and immigration rules is left
        # out of the needs and the grant (DSS Manual 0210.005.10).
        person = spm_unit.members
        member = person("mo_tanf_is_assistance_unit_member", period)
        status_eligible = person("mo_tanf_immigration_status_eligible", period)
        return spm_unit.sum(member & status_eligible)
