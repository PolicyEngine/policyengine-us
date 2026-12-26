import numpy as np

from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


def nm_ui_calculated_weekly_amount(high_quarter_wages, wba_parameters):
    """53.5% of 1/13 of high-quarter wages, before the limits and rounding."""
    # Work in whole cents before taking a percentage.
    replaced_cents = np.round(
        whole_cents(high_quarter_wages) * wba_parameters.high_quarter_rate, 6
    )
    return replaced_cents / (wba_parameters.weeks_per_quarter * 100)
