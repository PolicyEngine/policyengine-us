from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.ssi_couple_computation_applies import (
    ssi_facility_separates_spouses,
)


class ssi_blind_or_disabled_working_student_exclusion_monthly(Variable):
    value_type = float
    entity = Person
    label = "Monthly SSI working student earned income exclusion"
    unit = USD
    definition_period = MONTH
    defined_for = "is_ssi_blind_or_disabled_working_student_exclusion_eligible"
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-sec416-1112.pdf",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0500820510",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        earned = person("ssi_earned_income_after_spousal_loss", period)
        joint = person("ssi_claim_is_joint", period.this_year)
        if np.any(joint):
            separate = joint & ssi_facility_separates_spouses(person, period)
            earned = where(separate, person("ssi_earned_income", period), earned)
        return ssi_monthly_student_exclusion(earned, period, parameters)


def ssi_monthly_student_exclusion(earned, period, parameters, *, first_month=1):
    student = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    monthly_exclusion = min_(student.amount, max_(earned, 0))
    # The annual earnings inputs imply the same earnings in preceding months.
    used = monthly_exclusion * (period.start.month - first_month)
    return min_(monthly_exclusion, max_(student.cap - used, 0))
