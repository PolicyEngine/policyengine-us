"""Monthly countable income under SSI methodology."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


def ssi_countable_income(
    person, period, parameters, parent_deemed=None, *, earned=None, spousal_deemed=None
):
    """Apply SSI exclusions to the budget, with optional state-program inputs."""
    if earned is None:
        earned = person("ssi_marital_earned_income", period)
    both_eligible = person("ssi_couple_computation_applies", period)
    student_exclusion = person(
        "ssi_blind_or_disabled_working_student_exclusion_monthly", period
    )
    if np.any(both_eligible & (student_exclusion > 0)):
        couple_exclusion = _ssi_couple_total(
            person, period.this_year, student_exclusion
        )
        student_exclusion = where(both_eligible, couple_exclusion, student_exclusion)
    earned_income = max_(
        earned - student_exclusion,
        0,
    )

    # SSI's marital income variables already combine eligible spouses' income.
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
            both_eligible,
            personal_countable / 2,
            personal_countable + spousal_deemed,
        ),
    )
