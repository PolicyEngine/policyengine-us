"""SSI student earned income exclusion, POMS SI 00820.510 and SI 01320.185."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


def ssi_earned_in_month(person, month, *, parent_wages=None):
    """Honor monthly-supplied ssi_earned_income before falling back to year/12."""
    supplied = monthly_input(person, month, "ssi_earned_income")
    if supplied is not None:
        return supplied
    earned = person("ssi_earned_income", month)
    if parent_wages is None or not np.any(parent_wages >= 0):
        return earned
    # Replace only the wage component. As in ssi_earned_income, cafeteria
    # plan premiums cannot reduce earnings from other sources.
    wages = person("employment_income", month)
    premiums = max_(0, person("pre_tax_health_insurance_premiums", month))
    old_net = wages - min_(max_(0, wages), premiums)
    new_net = max_(0, parent_wages - premiums)
    return where(parent_wages >= 0, earned - old_net + new_net, earned)


def ssi_student_earnings(person, period, parameters, earned):
    """Deemors and ineligible children need not be blind or disabled."""
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    year = period.this_year
    student = person("is_full_time_student", year) & (person("age", year) < p.age_limit)
    return where(student, max_(0, earned), 0)


def _eligible_month(person, month, family_budget, *, pool_any=None):
    # Calculated eligibility depends on countable income through resource
    # deeming. Only supplied months can establish gaps without a cycle.
    eligible = monthly_input(person, month, "is_ssi_eligible")
    if eligible is None:
        return np.ones(person.count, dtype=bool)
    if family_budget:
        # A parent has one exclusion across all child recipients, including
        # children in a co-resident spouse's separate tax unit. Sibling
        # allocations also start with recipient eligibility (SI 01320.185 B.3),
        # whether the recipient is a child or an adult claimant.
        if pool_any is not None:
            return pool_any(eligible)
        return person.tax_unit.any(eligible)
    return eligible


def ssi_student_exclusion(
    person,
    period,
    parameters,
    student_earnings,
    *,
    family_budget=False,
    deemor=False,
    pool_any=None,
    couple_test=None,
):
    """Apply one monthly and yearly limit to the student's or pair's earnings."""
    earnings_for = (
        student_earnings
        if callable(student_earnings)
        else (lambda _m: student_earnings)
    )
    own_period = earnings_for(period)
    if not np.any(own_period):
        return own_period

    claimant = not (family_budget or deemor)
    # A caller can name the couple itself, because Medicaid and CAPI count
    # spouses together whom SSI pays separately.
    has_couple = claimant and couple_test is not None
    if claimant and np.any(person.marital_unit.nb_persons() > 1):
        has_couple = True

    def joint_for(month):
        if not has_couple:
            return False
        if couple_test is not None:
            return couple_test(person, month)
        return person("ssi_couple_computation_applies", month)

    joint_period = joint_for(period)

    def month_data(month):
        own = earnings_for(month)
        p = parameters(
            month
        ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
        eligible = _eligible_month(person, month, family_budget, pool_any=pool_any)
        joint = joint_for(month)
        if not p.extended:
            eligible = eligible & np.logical_not(deemor | joint)
        own_elig = where(eligible, own, 0)
        if has_couple:
            pooled_elig = where(
                joint,
                _ssi_couple_total(person, period.this_year, own_elig),
                own_elig,
            )
        else:
            pooled_elig = own_elig
        # SI 00820.510 B.5 carries over actual use on a terminated record.
        if claimant and month != period:
            prior = monthly_input(
                person, month, "ssi_blind_or_disabled_working_student_exclusion_monthly"
            )
            if prior is not None:
                amt = where(
                    joint,
                    _ssi_couple_total(person, period.this_year, prior),
                    prior,
                )
                return amt, own_elig, pooled_elig, joint
        return min_(p.amount, pooled_elig), own_elig, pooled_elig, joint

    def prior_usage(month):
        amt, _, _, joint_m = month_data(month)
        if has_couple:
            return where(
                joint_period & ~joint_m,
                _ssi_couple_total(person, period.this_year, amt),
                amt,
            )
        return amt

    # Count only eligible months using each month's earnings, resetting in January.
    p = parameters(
        period
    ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
    previous = period.this_year.get_subperiods(MONTH)[: period.start.month - 1]
    used = sum(prior_usage(month) for month in previous)
    period_amt, own_elig_period, pooled_elig_period, _ = month_data(period)
    exclusion = min_(period_amt, max_(0, p.cap - used))
    if not np.any(joint_period):
        return exclusion
    # Allocate the single couple exclusion in proportion to each eligible
    # student spouse's wages in this month.
    return where(
        joint_period,
        exclusion
        * own_elig_period
        / where(pooled_elig_period > 0, pooled_elig_period, 1),
        exclusion,
    )
