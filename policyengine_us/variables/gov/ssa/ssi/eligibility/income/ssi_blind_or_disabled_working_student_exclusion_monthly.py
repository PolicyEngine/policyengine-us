from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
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

        earned = person("ssi_earned_income", period)
        return ssi_monthly_student_exclusion(earned, period, parameters)


def ssi_monthly_student_exclusion(earned, period, parameters):
    student = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    monthly_exclusion = min_(student.amount, max_(earned, 0))
    # The annual earnings inputs imply the same earnings in preceding months.
    used = monthly_exclusion * (period.start.month - 1)
    return min_(monthly_exclusion, max_(student.cap - used, 0))
