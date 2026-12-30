import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states._ui_wages_left import read_wages_left


def wages_used(person, period, name):
    """The base-period wages that the claim rests on.

    name is the input that holds all the wages. A claimant who falls short of
    the requalifying test has only the wages left after the law takes any away,
    from the input of the same name that ends in "after_removal", or from this one if
    the total shows that nothing was lost (read_wages_left).

    Both count to the nearest cent, in single precision. That is enough for the
    weekly and maximum amounts, which stop well below $131,072.
    """
    names = ("sd_ui_base_period_wages", "sd_ui_high_quarter_wages")
    left = read_wages_left(person, period, *names)[names.index(name)]
    meets_test = person("sd_ui_meets_requalifying_test", period)
    used = np.where(meets_test, person(name, period), left)
    return (whole_cents(used) / 100).astype(np.float32)
