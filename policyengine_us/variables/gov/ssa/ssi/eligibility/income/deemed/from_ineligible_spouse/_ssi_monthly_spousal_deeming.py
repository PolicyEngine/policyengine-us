"""Income remaining after child allocations and monthly spousal deeming."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_income_after_support import (
    ineligible_spouse_income_after_support,
)


def ssi_spouse_deemed_earned_income(
    person, period, parameters, earned_income=None, allocations=None
):
    """The spouse's earnings after support paid, the student exclusion and allocations.

    ``earned_income`` replaces each person's own monthly earnings for a state
    that measures them by its own rules.
    """
    if allocations is None:
        allocations = person("ssi_spousal_deeming_child_allocations", period)
    # First, (a) determine the ineligible spouse's income, less the support
    # the spouse pays (416.1161(a)(10)).
    unearned, earned = ineligible_spouse_income_after_support(
        person, period, earned=earned_income
    )
    # SI 00820.510 E.1 gives a student spouse a separate exclusion even if the
    # claimant is also a working student.
    student_exclusion = ssi_student_exclusion(
        person,
        period,
        parameters,
        lambda month: person("ssi_ineligible_spouse_student_earned_income", month),
        deemor=True,
    )
    earned = max_(0, earned - student_exclusion)
    # Next, (b) child allocations come off unearned income first, so only the
    # remaining allocations come off earned income.
    return max_(0, earned - max_(0, allocations - unearned))


def ssi_spouse_deemed_unearned_income(person, period, allocations=None):
    """The spouse's unearned income after support paid and child allocations."""
    if allocations is None:
        allocations = person("ssi_spousal_deeming_child_allocations", period)
    unearned, _ = ineligible_spouse_income_after_support(person, period)
    return max_(0, unearned - allocations)


def ssi_spouse_deeming_applies(
    person, period, parameters, spouse_earned=None, spouse_unearned=None
):
    """Deem income when the spouse has more left than the difference in rates."""
    # is_ssi_spousal_deeming_applies_monthly adds the exception for the $30
    # facility rate in 20 CFR 416.1163(f)(5).
    if spouse_earned is None:
        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
    if spouse_unearned is None:
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        )
    p = parameters(period).gov.ssa.ssi.amount
    return person("is_ssi_aged_blind_disabled", period) & (
        spouse_earned + spouse_unearned > p.couple - p.individual
    )


def ssi_spouse_deemed_income(
    person,
    period,
    parameters,
    *,
    individual_earned=None,
    spouse_earned=None,
    spouse_unearned=None,
    deeming_applies=None,
    general_exclusion=None,
    in_kind_support=None,
):
    """Apply the same exclusions to the combined budget and claimant's own budget.

    ``in_kind_support`` replaces SSI's in-kind support and maintenance (ISM).
    """
    if deeming_applies is None:
        deeming_applies = person("is_ssi_spousal_deeming_applies_monthly", period)
    if spouse_earned is None:
        spouse_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
    if spouse_unearned is None:
        spouse_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        )
    if individual_earned is None:
        # Both comparison budgets exclude the claimant's own student wages.
        individual_earned = max_(
            0,
            person("ssi_earned_income_after_spousal_loss", period)
            - person("ssi_blind_or_disabled_working_student_exclusion_monthly", period),
        )

    # SI 01320.150 B.1.a counts the claimant's ISM in both budgets, so their
    # difference applies the general exclusion once.
    if in_kind_support is None:
        in_kind_support = person("ssi_in_kind_support_and_maintenance_monthly", period)
    individual_unearned = person("ssi_unearned_income", period) + in_kind_support
    alone = _apply_ssi_exclusions_monthly(
        individual_earned, individual_unearned, parameters, period, general_exclusion
    )
    couple = _apply_ssi_exclusions_monthly(
        individual_earned + spouse_earned,
        individual_unearned + spouse_unearned,
        parameters,
        period,
        general_exclusion,
    )
    return where(
        person("is_ssi_aged_blind_disabled", period),
        deeming_applies * max_(0, couple - alone),
        0,
    )
