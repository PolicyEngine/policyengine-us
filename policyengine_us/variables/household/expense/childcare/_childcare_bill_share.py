from policyengine_us.model_api import *


def childcare_bill_share(spm_unit, period, covered):
    """The part of the SPM unit's child care bill that pays for covered members.

    Each member's pre-subsidy charge weights the share. The model records the
    subsidy for the whole unit, so a deduction that applies this share to
    childcare_expenses assumes the subsidy pays the same part of each member's
    charge. A unit with no member charges keeps the whole expense.
    """
    charge = max_(spm_unit.members("pre_subsidy_childcare_expenses", period), 0)
    total = spm_unit.sum(charge)
    return np.divide(
        spm_unit.sum(charge * covered),
        total,
        out=np.ones_like(total),
        where=total > 0,
    )
