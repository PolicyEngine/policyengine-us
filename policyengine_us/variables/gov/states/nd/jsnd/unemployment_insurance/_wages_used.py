import numpy as np

from policyengine_us.variables.gov.states._ui_wages_left import read_wages_left

RECORD = (
    "nd_ui_base_period_wages",
    "nd_ui_high_quarter_wages",
    "nd_ui_second_high_quarter_wages",
    "nd_ui_third_high_quarter_wages",
    "nd_ui_quarters_with_wages",
)


def nd_ui_wages_used(person, period, *names):
    """The base-period inputs that the claim rests on, in the order of names.

    A claimant who falls short of the requalifying test has only the wages left
    after the law takes any away, entered in the "after_removal" inputs. If the total
    shows that nothing was lost, a blank one is taken from the full record
    (read_wages_left).
    """
    meets_test = person("nd_ui_meets_requalifying_test", period)
    left = dict(zip(RECORD, read_wages_left(person, period, *RECORD), strict=True))
    return [np.where(meets_test, person(name, period), left[name]) for name in names]
