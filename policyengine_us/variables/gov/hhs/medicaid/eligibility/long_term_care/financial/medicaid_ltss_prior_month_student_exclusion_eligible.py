from policyengine_us.model_api import *


class medicaid_ltss_prior_month_student_exclusion_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid LTSS applicant was eligible for SSI or Medicaid student exclusion in this prior month"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a blind or disabled Medicaid LTSS "
        "applicant under age 22 was actually eligible for SSI or Medicaid "
        "in this prior calendar month, so earned income excluded under the "
        "SSI student earned-income exclusion (20 CFR § 416.1112(c)(3); "
        "SSA POMS SI 00820.510) counts against the annual calendar-year cap. "
        "Private-pay institutional months without SSI or Medicaid eligibility "
        "do not consume the annual cap. A monthly formula resets this input "
        "to False in unspecified months."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        return False
