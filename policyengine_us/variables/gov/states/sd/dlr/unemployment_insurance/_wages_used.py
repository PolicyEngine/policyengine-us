import numpy as np

from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wages_left import read_wages_left


def wages_used(person, period, name):
    """The base-period wages that the claim rests on.

    name is the input that holds all the wages. A claimant who falls short of
    the requalifying test has only the wages left after the law takes any away,
    from the input of the same name that ends in "after_removal", or from this one if
    the total shows that nothing was lost (read_wages_left). Both are in double
    precision, so wages that grew into a later year are not rounded up to a cent.
    """
    wages = claim_wages(person)
    names = ("sd_ui_base_period_wages", "sd_ui_high_quarter_wages")
    left = read_wages_left(wages, period, *names)[names.index(name)]
    meets_test = person("sd_ui_meets_requalifying_test", period)
    return np.where(meets_test, wages(name, period), left)
