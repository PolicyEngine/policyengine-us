from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)


class ssi_blind_or_disabled_working_student_exclusion_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI working student earned income exclusion in the month"
    unit = USD
    definition_period = MONTH
    reference = "https://secure.ssa.gov/poms.nsf/lnx/0500820510"

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        student = parameters(
            period
        ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
        earned = max_(0, person("ssi_earned_income", period))
        # Annual earnings inputs imply the same earnings in earlier months.
        monthly_limit = min_(student.amount, earned)
        used = monthly_limit * (period.start.month - 1)
        remaining = max_(0, student.cap - used)
        eligible = person(
            "is_ssi_blind_or_disabled_working_student_exclusion_eligible",
            period.this_year,
        )
        return where(eligible, min_(monthly_limit, remaining), 0)
