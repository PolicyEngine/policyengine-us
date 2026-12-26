from policyengine_us.model_api import *


class mt_tanf_meets_work_requirements(Variable):
    value_type = bool
    entity = SPMUnit
    label = (
        "Montana TANF parents meet participation hours through paid work or exemption"
    )
    documentation = (
        "This paid-hours indicator feeds the Medicaid community engagement "
        "test. It omits other qualifying activities and does not determine "
        "the Montana TANF grant."
    )
    definition_period = MONTH
    reference = (
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF705.1.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_working = person("mt_tanf_is_working", period)
        is_disabled = person("is_disabled", period.this_year)
        parent = person("mt_tanf_payment_eligible_parent", period)
        return ~spm_unit.any(parent & ~is_disabled & ~is_working)
