import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


def nd_ui_unbounded_weekly_amount(person, period, divisor):
    """1/65 of the two highest quarters and half the third, in whole dollars."""
    # Work in whole cents before dividing and rounding down.
    two_and_half_quarters_cents = (
        whole_cents(person("nd_ui_high_quarter_wages", period))
        + whole_cents(person("nd_ui_second_high_quarter_wages", period))
        + whole_cents(person("nd_ui_third_high_quarter_wages", period)) / 2
    )
    return np.floor(two_and_half_quarters_cents / (divisor * 100))
