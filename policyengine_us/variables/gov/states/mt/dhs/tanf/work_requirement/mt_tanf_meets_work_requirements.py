from policyengine_us.model_api import *


class mt_tanf_meets_work_requirements(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Every adult in the Montana TANF household is disabled or a parent with enough paid hours"
    documentation = (
        "True when everyone in the household is an eligible child, is disabled, "
        "or is a parent who reaches the participation threshold through paid "
        "work. Another adult who isn't disabled, such as a grown child claimed "
        "as a dependent, makes it false even outside the assistance unit. "
        "This paid-hours indicator feeds the Medicaid community engagement "
        "test. It omits other qualifying activities. The Montana TANF grant "
        "reads it only where the entries leave the case open or show two families."
    )
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF705.1.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_working = person("mt_tanf_is_working", period)
        is_disabled = person("is_disabled", period.this_year)
        work_requirement_exempt = person("mt_tanf_eligible_child", period) | is_disabled
        meets_work_requirements = is_working | work_requirement_exempt
        return spm_unit.sum(~meets_work_requirements) == 0
