"""Retain the California WDP screens' existing annual income approximation."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _spouse_income_for_wdp_only_worker(person, period, parameters):
    """Return the year's spouse income, by SSI's steps, without SSI's status test.

    SSI deems nothing to a person it doesn't find aged, blind or disabled, so
    its deemed amounts are zero for a worker who is disabled for this program
    alone. These are the steps of the monthly ssi_unearned_income_deemed_from_
    ineligible_spouse and ssi_earned_income_deemed_from_ineligible_spouse (20
    CFR 416.1163(a) and (b)): the support the spouse pays, the student
    exclusion and the ineligible children's allocations come off. The caller
    applies the comparison in (d).
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_ineligible_spouse = (spouse >= 0) & ~person(
        "is_ssi_aged_blind_disabled", period
    )[safe_spouse]
    if not has_ineligible_spouse.any():
        return np.zeros(person.count)

    def after_support(month):
        unearned = person("ssi_unearned_income", month)[safe_spouse]
        earned = person("ssi_earned_income", month)[safe_spouse]
        support = max_(
            0, add(person, month, ["child_support_expense", "alimony_expense"])
        )[safe_spouse]
        return (
            has_ineligible_spouse * max_(0, unearned - support),
            has_ineligible_spouse * max_(0, earned - max_(0, support - unearned)),
        )

    def student_earnings(month):
        student_earned = person("ssi_student_earned_income", month)[safe_spouse]
        return min_(student_earned, after_support(month)[1])

    total = np.zeros(person.count)
    for month in period.get_subperiods(MONTH):
        unearned, earned = after_support(month)
        earned = max_(
            0,
            earned
            - ssi_student_exclusion(
                person, month, parameters, student_earnings, deemor=True
            ),
        )
        allocations = person("ssi_spousal_deeming_child_allocations", month)
        total += max_(0, unearned + earned - allocations)
    return total


def ca_wdp_annual_spousal_deeming_applies(person, period, parameters):
    """Apply the SSI differential to the screens' annual income budget.

    The worker's status is this program's own disability test, which has no
    substantial gainful activity screen. So a raise that ends SSI's disability
    finding leaves the spouse's income in the budget. Whether the spouse is
    ineligible stays SSI's question.

    A supplied annual flag takes precedence, as when the screens read
    is_ssi_spousal_deeming_applies directly.
    """
    supplied = annual_input(person, period, "is_ssi_spousal_deeming_applies")
    if supplied is not None:
        return supplied
    worker = (
        person("ca_wdp_disability_eligible", period)
        & person("ca_wdp_immigration_status_eligible", period)
        & ~person("is_ssi_eligible_spouse", period)
    )
    ssi_deemed_income = add(
        person,
        period,
        [
            "ssi_earned_income_deemed_from_ineligible_spouse",
            "ssi_unearned_income_deemed_from_ineligible_spouse",
        ],
    )
    spouse_income = where(
        person("is_ssi_aged_blind_disabled", period),
        ssi_deemed_income,
        _spouse_income_for_wdp_only_worker(person, period, parameters),
    )
    p = parameters(period).gov.ssa.ssi.amount
    return worker & (spouse_income > (p.couple - p.individual) * MONTHS_IN_YEAR)
