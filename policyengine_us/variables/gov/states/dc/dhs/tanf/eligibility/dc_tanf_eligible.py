from policyengine_us.model_api import *


class dc_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = (
        "https://dhs.dc.gov/service/tanf-district-families",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19b#(a)(2)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        basic = spm_unit("dc_tanf_basic_eligibility_requirements", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        meets_work = spm_unit("dc_tanf_meets_work_requirements", period)
        # The Code asks an applicant for an assessment and an orientation, not for
        # hours of work (§ 4-205.19b(a)(2), (a-1)). Where the entries leave the unit or
        # the family's cash aid open, the model's test of hours still decides.
        # Enrolled recipients who fail get a benefit sanction instead (in dc_tanf).
        needs_no_hours = spm_unit("dc_tanf_applicant_needs_no_hours", period)
        return basic & (enrolled | meets_work | needs_no_hours)
