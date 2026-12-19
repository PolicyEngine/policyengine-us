"""The student earned income exclusion, month by month within the year."""

from policyengine_us.model_api import *


def working_student_exclusion_by_month(
    person, period, parameters, *, combine_couple=False
):
    """Return the student earned income exclusion for the month `period`.

    20 CFR 416.1112(c)(3) sets "monthly and yearly maximum amounts". POMS SI
    00820.510 B.5 applies the exclusion "consecutively to months in which
    there is earned income until the maximum yearly exclusion is exhausted or
    the individual is no longer a student under age 22". So each month
    excludes the smaller of that month's earnings, the monthly amount, and
    what is left of the yearly amount after the earlier months of the year.
    Annual earnings inputs imply the same earnings in every month, as in
    `ssi_ineligible_child_allocation_monthly`.

    With `combine_couple`, the exclusion is the eligible couple's: POMS SI
    00820.510 E.2 says it "applies only once to the combined earnings of the
    couple, even if both members of the couple are students and are working",
    so one monthly amount and one yearly amount serve both spouses.
    """
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    eligible = person(
        "is_ssi_blind_or_disabled_working_student_exclusion_eligible",
        period.this_year,
    )
    earned = max_(person("ssi_earned_income", period), 0)
    excludable = min_(earned, p.amount) * eligible
    if combine_couple:
        excludable = min_(person.marital_unit.sum(excludable), p.amount)
    used = excludable * (period.start.month - 1)
    return min_(excludable, max_(p.cap - used, 0))
