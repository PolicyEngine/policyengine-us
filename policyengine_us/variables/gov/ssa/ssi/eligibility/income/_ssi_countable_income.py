"""Monthly countable income under SSI methodology."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


def ssi_countable_income(
    person,
    period,
    parameters,
    parent_deemed=None,
    unearned_income=None,
    *,
    earned_income=None,
    spousal_deemed=None,
    in_kind_support=None,
    student_exclusion=None,
    couple_computation=None,
):
    """Apply SSI exclusions, allowing Medicaid to supply its own couple budget.

    ``unearned_income`` replaces the person's own (or eligible couple's
    combined) unearned income for a program that counts sources SSI excludes.
    ``earned_income`` replaces their earnings before the student exclusion.
    ``in_kind_support`` replaces SSI's in-kind support and maintenance (ISM).
    """
    # SI 00820.510 E.2 applies one student exclusion to the same spouses
    # whose wages enter the budget.
    if student_exclusion is None:
        student_exclusion = _ssi_couple_income(
            person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
        )
    # SSI's marital income variables already combine eligible spouses' income.
    if earned_income is None:
        earned_income = person("ssi_marital_earned_income", period)
    earned_income = max_(0, earned_income - student_exclusion)

    if unearned_income is None:
        unearned_income = person("ssi_marital_unearned_income", period)
    if parent_deemed is None:
        parent_deemed = person(
            "ssi_unearned_income_deemed_from_ineligible_parent_monthly", period
        )

    # Count ISM before exclusions under 20 CFR 416.1140.
    if in_kind_support is None:
        in_kind_support = person("ssi_in_kind_support_and_maintenance_monthly", period)

    total_unearned = unearned_income + parent_deemed + in_kind_support

    personal_countable = _apply_ssi_exclusions(
        earned_income,
        total_unearned,
        parameters,
        period,
        monthly=True,
    )

    # Each eligible spouse takes half the couple's countable income.
    if couple_computation is None:
        couple_computation = person("ssi_couple_computation_applies", period)

    # Add deemed spouse income after excluding the individual's own income.
    if spousal_deemed is None:
        spousal_deemed = person(
            "ssi_income_deemed_from_ineligible_spouse_monthly", period
        )

    # State programs can apply SSI income rules with different immigration tests.
    is_aged_blind_disabled = person("is_ssi_aged_blind_disabled", period)

    return where(
        ~is_aged_blind_disabled,
        0,
        where(
            couple_computation,
            personal_countable / 2,
            personal_countable + spousal_deemed,
        ),
    )
