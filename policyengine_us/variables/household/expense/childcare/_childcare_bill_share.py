from policyengine_us.model_api import *


def childcare_bill_share(spm_unit, period, covered):
    """The part of the SPM unit's child care bill that pays for covered members.

    The pre-subsidy charges of the members who share the bill
    (shares_childcare_bill) weight the share. A charge entered for anyone
    else, such as a parent, says nothing about whose care it buys, so it
    doesn't move the share: when the members who share the bill hold no
    charge, the unit keeps the whole expense, as it does with no charges at
    all. The model records the subsidy for the whole unit, so a deduction
    that applies this share to childcare_expenses assumes the subsidy pays
    the same part of each member's charge.
    """
    person = spm_unit.members
    charge = max_(person("pre_subsidy_childcare_expenses", period), 0) * person(
        "shares_childcare_bill", period
    )
    total = spm_unit.sum(charge)
    return np.divide(
        spm_unit.sum(charge * covered),
        total,
        out=np.ones_like(total),
        where=total > 0,
    )
