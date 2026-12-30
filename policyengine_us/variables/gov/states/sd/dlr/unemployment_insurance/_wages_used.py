import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import whole_cents
from policyengine_us.variables.gov.states._ui_wages_left import read_wages_left


def wages_used(person, period, name):
    """The base-period wages that the claim rests on.

    name is the input that holds all the wages. A claimant who falls short of
    the requalifying test has only the wages left after the law takes any away,
    from the input of the same name that ends in "after_removal", or from this one if
    the total shows that nothing was lost (read_wages_left). Those count to
    the nearest cent, in the precision of the full record. That is enough for the
    weekly and maximum amounts, which stop well below $131,072.
    """
    all_wages = person(name, period)
    names = ("sd_ui_base_period_wages", "sd_ui_high_quarter_wages")
    left = read_wages_left(person, period, *names)[names.index(name)]
    wages_left = whole_cents(left) / 100
    return np.where(
        person("sd_ui_meets_requalifying_test", period),
        all_wages,
        wages_left.astype(all_wages.dtype),
    )
