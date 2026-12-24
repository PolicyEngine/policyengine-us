import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


def wages_used(person, period, name):
    """The base-period wages that the claim rests on.

    name is the input that holds all the wages. A claimant who falls short of
    the requalifying test has only the wages left after the law takes some away,
    from the input of the same name that ends in "after_removal". Those count to
    the nearest cent.
    """
    all_wages = person(name, period)
    wages_left = whole_cents(person(f"{name}_after_removal", period)) / 100
    return np.where(
        person("sd_ui_meets_requalifying_test", period),
        all_wages,
        wages_left.astype(all_wages.dtype),
    )
