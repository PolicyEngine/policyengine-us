from policyengine_us.model_api import *


class medicaid_ltss_is_ssi_regularly_attending_student(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant is a regularly attending student under SSI rules"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a blind or disabled Medicaid LTSS "
        "applicant under age 22 is regularly attending school, college, "
        "university, or job training under 20 C.F.R. § 416.1861 (e.g., at "
        "least 8 hours per week at a college or university, or 12 hours per "
        "week in grades 7-12) AND is in an eligibility month to which the "
        "SSI student earned-income exclusion (20 C.F.R. § 416.1112(c)(3); "
        "SSA POMS SI 00820.510) applies. A monthly formula resets this input "
        "to False in unspecified months so pre-eligibility months never "
        "consume the annual student exclusion cap."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1861.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        return False
