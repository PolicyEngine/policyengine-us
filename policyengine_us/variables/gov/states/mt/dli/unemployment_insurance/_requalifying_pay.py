from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states.mt.dli.unemployment_insurance._exact import (
    nearest_cents,
)


def has_requalifying_pay(wage_cents, person, period, parameters):
    """Whether covered pay, in whole cents, meets the MCA 39-51-2107 test.

    The test asks for the lesser of 3/13 of high quarter wages, rounded up to a
    cent, and six times the weekly benefit amount. Both are the new claim's.
    """
    p = parameters(period).gov.states.mt.dli.unemployment_insurance.eligibility
    high_quarter_wages = claim_wages(person)("mt_ui_high_quarter_wages", period)
    new_wba = person("mt_ui_weekly_benefit_amount", period)
    high_quarter_cents = nearest_cents(high_quarter_wages).astype(np.float64)
    # Round 3/13 up to a cent, so that no shortfall passes. Rounding to six
    # decimals first keeps float error from pushing an exact cent up to the next.
    share_cents = np.ceil(
        np.round(p.requalifying_high_quarter_share * high_quarter_cents, 6)
    ).astype(int)
    multiple = p.requalifying_wba_multiple * new_wba.astype(np.float64)
    multiple_cents = np.round(multiple * 100).astype(int)
    threshold_cents = min_(share_cents, multiple_cents)
    return (threshold_cents > 0) & (wage_cents >= threshold_cents)
