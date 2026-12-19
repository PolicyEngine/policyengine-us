"""SSI student earned income exclusion, POMS SI 00820.510 and SI 01320.185."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


def ssi_student_earnings(person, period, parameters, earned):
    """Deemors and ineligible children need not be blind or disabled."""
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    year = period.this_year
    student = person("is_full_time_student", year) & (person("age", year) < p.age_limit)
    return where(student, max_(0, earned), 0)


def _eligible_month(person, month, family_budget):
    # Calculated eligibility depends on countable income through resource
    # deeming. Only supplied months can establish gaps without a cycle.
    eligible = monthly_input(person, month, "is_ssi_eligible")
    if eligible is None:
        return True
    if family_budget:
        # A parent has one exclusion across all child recipients. Sibling
        # allocations also start with recipient eligibility (SI 01320.185
        # B.3). In spousal deeming the recipient may be an adult.
        child = person("is_child", month.this_year) & person(
            "is_ssi_aged_blind_disabled", month.this_year
        )
        recipient = child | ~person.tax_unit.any(child)
        return person.tax_unit.any(recipient & eligible)
    return eligible


def ssi_student_exclusion(
    person, period, parameters, student_earnings, *, family_budget=False, deemor=False
):
    """Apply one monthly and yearly limit to the student's or pair's earnings."""
    if not np.any(student_earnings):
        return student_earnings

    claimant = not (family_budget or deemor)
    own = student_earnings
    joint = False
    if claimant and np.any(person.marital_unit.nb_persons() > 1):
        joint = person("ssi_couple_computation_applies", period)
        student_earnings = where(
            joint, _ssi_couple_total(person, period.this_year, own), own
        )

    def month_amount(month):
        # SI 00820.510 B.5 carries over actual use on a terminated record.
        if claimant and month != period:
            prior = monthly_input(
                person, month, "ssi_blind_or_disabled_working_student_exclusion_monthly"
            )
            if prior is not None:
                return where(
                    joint, _ssi_couple_total(person, period.this_year, prior), prior
                )
        p = parameters(
            month
        ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
        eligible = _eligible_month(person, month, family_budget)
        if not p.extended:
            eligible = eligible & np.logical_not(deemor | joint)
        return where(eligible, min_(p.amount, student_earnings), 0)

    # Annual wages and school attendance are constant across months. Count
    # only eligible months and start again in January.
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    previous = period.this_year.get_subperiods(MONTH)[: period.start.month - 1]
    used = sum(month_amount(month) for month in previous)
    exclusion = min_(month_amount(period), max_(0, p.cap - used))
    if not np.any(joint):
        return exclusion
    # Allocate the single exclusion in proportion to each student's wages.
    # Each spouse's share is bounded by their own earnings.
    return exclusion * own / where(student_earnings > 0, student_earnings, 1)
