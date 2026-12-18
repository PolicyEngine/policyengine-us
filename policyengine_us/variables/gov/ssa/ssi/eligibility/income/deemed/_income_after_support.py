"""A deemor's own income net of the support they pay (20 CFR 416.1161(a)(10))."""

from policyengine_us.model_api import *


def income_after_support(person, period, unearned, earned):
    """Return each person's unearned and earned income less the child support
    and alimony that person pays.

    416.1161(a)(10) excludes "income used to comply with the terms of
    court-ordered support, or support payments enforced under title IV-D of
    the Act" from the income of "an ineligible spouse or parent". POMS SI
    01320.145 C.3 deducts the support "first from gross unearned income" and
    uses "any remaining balance to reduce gross earned income".

    The person's child support and alimony expenses are treated as such
    payments. `unearned` and `earned` are each person's own income for the
    period; annual expenses read for a month come back as a twelfth of the
    year.
    """
    support = max_(0, add(person, period, ["child_support_expense", "alimony_expense"]))
    unearned_after_support = max_(0, unearned - support)
    remaining_support = max_(0, support - unearned)
    earned_after_support = max_(0, earned - remaining_support)
    return unearned_after_support, earned_after_support
