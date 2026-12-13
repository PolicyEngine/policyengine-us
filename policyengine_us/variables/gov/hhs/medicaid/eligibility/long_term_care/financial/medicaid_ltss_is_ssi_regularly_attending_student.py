from policyengine_us.model_api import *


class medicaid_ltss_is_ssi_regularly_attending_student(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant regularly attends school under SSI student exclusion rules"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a blind or disabled Medicaid LTSS "
        "applicant under age 22 (unmarried or married if qualifying under "
        "SSA rules) is regularly attending school under 20 CFR § 416.1861 "
        "(such as at least 8 hours per week at a college or university, "
        "12 hours per week in grades 7-12, or qualifying homebound or "
        "job-training instruction) for the SSI student earned-income "
        "exclusion under 20 CFR § 416.1112(c)(3) and POMS SI 00820.510. Use "
        "this input alongside or instead of annual is_full_time_student when "
        "part-time attendance meets SSI regular-attendance standards or when "
        "attendance begins or ends mid-year (an explicit monthly False "
        "overrides annual is_full_time_student for that month only). A "
        "monthly formula resets this input to False in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1861.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        return False
