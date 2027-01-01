from policyengine_us.model_api import *


def within_home_cap(tax_unit, rebate, cap):
    """A return's part of a rebate that one home gets only up to a cap.

    The Department of Energy limits rebates for each dwelling unit. The
    returns in a home share the cap in proportion to their rebates.
    """
    first = tax_unit.members_position == 0
    home = tax_unit.household.sum(tax_unit.project(rebate) * first)
    part = np.divide(rebate, home, out=np.ones_like(home), where=home > 0)
    return where(home > cap, cap * part, rebate)
