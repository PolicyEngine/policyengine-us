from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    dc_tanf_early_cut,
    dc_tanf_earlier_sanction_rate,
)


class dc_tanf_work_sanction_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC TANF work sanction rate"
    unit = "/1"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19f",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
        "https://dhs.dc.gov/service/temporary-cash-assistance-needy-families-tanf",
    )

    def formula(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period)
        meets_work_requirements = spm_unit("dc_tanf_meets_work_requirements", period)
        rate = parameters(period).gov.states.dc.dhs.tanf.work_requirement.sanction.rate
        person = spm_unit.members
        member = person("dc_tanf_is_assistance_unit_member", period)
        advance, _ = dc_tanf_early_cut(person, period, parameters, member)
        advance = spm_unit.any(advance)
        earlier_rate = dc_tanf_earlier_sanction_rate(parameters, period)
        rate = where(advance, earlier_rate, rate)
        # CPS does not observe applicant-side orientation / IRP compliance. Restrict
        # the sanction proxy to enrolled recipients, where we at least observe TANF
        # participation and can use work-requirement status as a continuing-case proxy.
        sanctioned = enrolled & ~meets_work_requirements
        return where(sanctioned, rate, 0)
