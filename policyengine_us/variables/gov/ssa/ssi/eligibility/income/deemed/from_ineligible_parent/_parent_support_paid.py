"""The support a parent pays, which comes off income before deeming."""

from policyengine_us.model_api import *


def support_paid_from_income(person, period, unearned, earned, deducted=True):
    """Split the support each person pays in a month by the income it uses.

    20 CFR 416.1161(a)(10) leaves out a parent's "income used to comply with
    the terms of court-ordered support, or support payments enforced under
    title IV-D of the Act". POMS SI 01320.145 C.3 deducts it "first from gross
    unearned income" and then from gross earned income. It takes no more than
    the income of the parent who pays.

    child_support_expense holds legally mandated payments. `deducted` is
    False for the people whose program doesn't take them off.
    NOTE: alimony_expense isn't read. It can hold payments under a private
    agreement, which this rule doesn't leave out.
    """
    # An annual expense read for a month comes back as a twelfth of the year.
    support = deducted * max_(0, person("child_support_expense", period))
    from_unearned = min_(support, max_(0, unearned))
    from_earned = min_(support - from_unearned, max_(0, earned))
    return from_unearned, from_earned
