import numpy as np


def nd_ui_wages_used(person, period, *names):
    """The base-period inputs that the claim rests on, in the order of names.

    A claimant who falls short of the requalifying test has only the wages left
    after the law takes some away, entered in the "after_removal" inputs.
    """
    meets_test = person("nd_ui_meets_requalifying_test", period)
    return [
        np.where(
            meets_test, person(name, period), person(f"{name}_after_removal", period)
        )
        for name in names
    ]
