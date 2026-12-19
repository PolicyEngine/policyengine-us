"""Monthly countable income under SSI methodology."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._working_student_exclusion import (
    working_student_exclusion_by_month,
)


def ssi_countable_income(
    person, period, parameters, parent_deemed=None, unearned_income=None
):
    """Apply SSI exclusions with optional parental-deeming and unearned overrides.

    ``unearned_income`` replaces the person's own (or eligible couple's
    combined) unearned income for a program that counts sources SSI excludes.
    """
    # Apply the student exclusion to the individual's earned income.
    pre_reduction_earned_income = person("ssi_marital_earned_income", period)
    own_student_exclusion = person(
        "ssi_blind_or_disabled_working_student_exclusion_monthly", period
    )
    # An eligible couple's income is counted together (20 CFR 416.1802(b)(1)),
    # and the student exclusion comes before the $20, $65 and one-half
    # exclusions (416.1112(c)(3)). POMS SI 00820.510 E.2: "The SEIE applies
    # only once to the combined earnings of the couple, even if both members
    # of the couple are students and are working." So both spouses' halves
    # take the couple's exclusion: one monthly amount and one yearly amount
    # for the couple's combined earnings, used up month by month (POMS SI
    # 00820.510 B.5).
    both_eligible = person("ssi_couple_computation_applies", period)
    supplied = annual_input(
        person, period, "ssi_blind_or_disabled_working_student_exclusion"
    )
    if supplied is None:
        couple_student_exclusion = working_student_exclusion_by_month(
            person, period, parameters, combine_couple=True
        )
    else:
        # A supplied yearly exclusion keeps its even monthly spread.
        p = parameters(
            period
        ).gov.ssa.ssi.income.exclusions.blind_or_disabled_working_student
        couple_student_exclusion = min_(
            person.marital_unit.sum(own_student_exclusion * both_eligible),
            min_(p.amount, p.cap / MONTHS_IN_YEAR),
        )
    blind_disabled_working_student_income = where(
        both_eligible, couple_student_exclusion, own_student_exclusion
    )
    earned_income = max_(
        pre_reduction_earned_income - blind_disabled_working_student_income,
        0,
    )

    # SSI's marital income variables already combine eligible spouses' income.
    if unearned_income is None:
        unearned_income = person("ssi_marital_unearned_income", period)
    if parent_deemed is None:
        parent_deemed = person(
            "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
        )

    # Count ISM before exclusions under 20 CFR 416.1140.
    ism = person("ssi_in_kind_support_and_maintenance_monthly", period)

    total_unearned = unearned_income + parent_deemed + ism

    personal_countable = _apply_ssi_exclusions(
        earned_income,
        total_unearned,
        parameters,
        period,
        monthly=True,
    )

    # Each eligible spouse takes half the couple's countable income.

    # Add deemed spouse income after excluding the individual's own income.
    spousal_deemed = person("ssi_income_deemed_from_ineligible_spouse_monthly", period)

    # State programs can apply SSI income rules with different immigration tests.
    is_aged_blind_disabled = person("is_ssi_aged_blind_disabled", period)

    return where(
        ~is_aged_blind_disabled,
        0,
        where(
            both_eligible,
            personal_countable / 2,
            personal_countable + spousal_deemed,
        ),
    )
