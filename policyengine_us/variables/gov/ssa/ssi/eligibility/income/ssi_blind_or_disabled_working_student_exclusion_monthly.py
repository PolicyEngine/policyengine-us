from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
    supplied_budget_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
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
        year = period.this_year
        student = (
            person("is_ssi_blind_or_disabled_working_student_exclusion_eligible", year)
            > 0
        )
        joint = person("ssi_claim_is_joint", year)
        if not np.any(student & joint):
            return ssi_monthly_student_exclusion(earned, period, parameters)

        own_earnings = max_(person("ssi_earned_income", period), 0)
        spouse = _ssi_spouse_index(person, year)
        spouse_index = np.maximum(spouse, 0)
        used = np.zeros(person.count)
        # SI 00820.510 B.5 and E.2 carry prior exclusions forward and apply
        # one exclusion to each joint month's combined student earnings.
        for month in year.get_subperiods(MONTH)[: period.start.month]:
            limits = parameters(
                month
            ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
            pooled = person("ssi_couple_computation_applies", month) & (spouse >= 0)
            student_earnings = student * where(joint & ~pooled, own_earnings, earned)
            budget_earnings = student_earnings + where(
                pooled, student_earnings[spouse_index], 0
            )
            budget_used = used + where(pooled, used[spouse_index], 0)
            budget_exclusion = min_(
                min_(budget_earnings, limits.amount), max_(limits.cap - budget_used, 0)
            )
            # Attribute the pooled exclusion to the students by earnings share.
            # Separate budgets then carry forward each student's own exclusion.
            share = np.divide(
                student_earnings,
                budget_earnings,
                out=np.zeros_like(used),
                where=budget_earnings > 0,
            )
            exclusion = budget_exclusion * share
            if month != period:
                supplied = supplied_budget_value(
                    person,
                    month,
                    "ssi_blind_or_disabled_working_student_exclusion_monthly",
                )
                used += exclusion if supplied is None else supplied
        return exclusion


def ssi_monthly_student_exclusion(earned, period, parameters, *, first_month=1):
    student = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    monthly_exclusion = min_(student.amount, max_(earned, 0))
    # The annual earnings inputs imply the same earnings in preceding months.
    used = monthly_exclusion * (period.start.month - first_month)
    return min_(monthly_exclusion, max_(student.cap - used, 0))
