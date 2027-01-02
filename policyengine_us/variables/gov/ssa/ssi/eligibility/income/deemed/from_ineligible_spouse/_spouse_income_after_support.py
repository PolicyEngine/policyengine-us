"""An ineligible spouse's income before child allocations, net of support paid."""

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed._need_based_aid import (
    receives_need_based_aid,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ineligible_spouse_income_after_support(
    person, period, *, unearned=None, earned=None, support=None
):
    """Return the co-resident ineligible spouse's monthly unearned and earned
    income, less the support the spouse pays, for each claimant.

    20 CFR 416.1163(a) determines the ineligible spouse's income "using the
    appropriate exclusions in § 416.1161(a)", before the allocations for
    ineligible children in (b) and the comparison in (d). 416.1161(a)(10)
    excludes "income used to comply with the terms of court-ordered support,
    or support payments enforced under title IV-D of the Act". POMS SI
    01320.145 C.3 deducts the support "first from gross unearned income" and
    uses "any remaining balance to reduce gross earned income".

    The spouse's child support and alimony expenses are treated as such
    payments. A claimant with no ineligible spouse gets zero for both.

    ``unearned``, ``earned`` and ``support`` replace each person's own monthly
    amounts, for a program that needs them unrounded.
    """
    spouse = _ssi_spouse_index(person, period)
    safe_spouse = np.maximum(spouse, 0)
    has_ineligible_spouse = (spouse >= 0) & person("is_ssi_ineligible_spouse", period)[
        safe_spouse
    ]
    if unearned is None:
        unearned = person("ssi_unearned_income", period)
    if earned is None:
        # SI 00820.210 B.2.c takes the claimant's excess business loss off the
        # spouse's earnings.
        earned = person("ssi_earned_income_after_spousal_loss", period)
    if support is None:
        # Annual expenses read for a month come back as a twelfth of the year.
        support = add(person, period, ["child_support_expense", "alimony_expense"])
    unearned, earned = unearned[safe_spouse], earned[safe_spouse]
    support = max_(0, support)[safe_spouse]
    unearned_after_support = max_(0, unearned - support)
    remaining_support = max_(0, support - unearned)
    earned_after_support = max_(0, earned - remaining_support)
    # 416.1161(a)(2): SSI deems nothing from a spouse on need-based aid.
    counted = (
        has_ineligible_spouse & ~receives_need_based_aid(person, period)[safe_spouse]
    )
    return (
        where(counted, unearned_after_support, 0),
        where(counted, earned_after_support, 0),
    )
