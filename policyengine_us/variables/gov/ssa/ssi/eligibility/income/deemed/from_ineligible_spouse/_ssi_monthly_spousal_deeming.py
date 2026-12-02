"""Income remaining after child allocations and monthly spousal deeming."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _ineligible_spouse_income(person, period, income):
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_ineligible_spouse = (spouse >= 0) & person("is_ssi_ineligible_spouse", period)[
        safe_spouse
    ]
    return where(has_ineligible_spouse, income[safe_spouse], 0)


def ssi_spouse_deemed_earned_income(
    person, period, earned_income=None, allocations=None
):
    """Deduct any child allocations left after applying them to unearned income."""
    if earned_income is None:
        earned_income = person("ssi_earned_income_after_spousal_loss", period)
    if allocations is None:
        allocations = person("ssi_spousal_deeming_child_allocations", period)
    earned = _ineligible_spouse_income(person, period, earned_income)
    unearned = _ineligible_spouse_income(
        person, period, person("ssi_unearned_income", period)
    )
    return max_(0, earned - max_(0, allocations - unearned))


def ssi_spouse_deemed_unearned_income(person, period, allocations=None):
    """Deduct child allocations first from the ineligible spouse's unearned income."""
    if allocations is None:
        allocations = person("ssi_spousal_deeming_child_allocations", period)
    unearned = _ineligible_spouse_income(
        person, period, person("ssi_unearned_income", period)
    )
    return max_(0, unearned - allocations)


def ssi_spouse_deeming_applies(
    person, period, parameters, spouse_earned=None, spouse_unearned=None
):
    """Deem income when the spouse has more left than the difference in rates."""
    # SSI omits the exception in 20 CFR 416.1163(f)(5) (issue 10455).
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
):
    """Apply the same exclusions to the combined budget and claimant's own budget."""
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
        individual_earned = person("ssi_earned_income_after_spousal_loss", period)

    # SI 01320.150 B.1.a counts the claimant's ISM in both budgets, so their
    # difference applies the general exclusion once.
    individual_unearned = person("ssi_unearned_income", period) + person(
        "ssi_in_kind_support_and_maintenance_monthly", period
    )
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
