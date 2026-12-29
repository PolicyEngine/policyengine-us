"""Missouri's test for a later benefit year can deny the whole claim.

RSMo § 288.060.4 does not deny a claim outright. Until the claimant earns enough,
it bars the use of wages earned from the end of an earlier claim's base period to
the day that claim was filed. mo_ui_monetarily_eligible denies the whole claim
instead. Leaving aside pay earned before the earlier base period ended but paid after
it (see mo_ui), the two give the same result while a claimant who fails the test
cannot qualify on the insured wages earned since, which are below the insured
multiple of the weekly benefit amount. That amount is never above its maximum, so it
is enough that, in every modeled year:

1. the insured multiple of the maximum weekly benefit amount is below the least
   total wages the high-quarter test accepts, and
2. it is below the least total wages the alternate test accepts.

If a change to an amount breaks either one, the model needs the barred wages as an
input of their own.
"""

import pytest

from policyengine_us.system import system

FIRST_YEAR = 2023  # mo_ui_monetarily_eligible starts here
LAST_YEAR = 2040


@pytest.mark.parametrize("year", range(FIRST_YEAR, LAST_YEAR + 1))
def test_insured_wages_that_fail_the_test_cannot_qualify_alone(year):
    p = system.parameters(f"{year}-01-01").gov.states.mo.dolir.unemployment_insurance
    e = p.eligibility
    highest_failing_wages = e.requalifying_insured_wba_multiple * p.wba.max_amount
    least_high_quarter_total = e.min_high_quarter_wages * e.min_total_wages_multiplier
    least_alternate_total = e.taxable_wage_base * e.taxable_wage_base_multiplier
    assert highest_failing_wages < least_high_quarter_total
    assert highest_failing_wages < least_alternate_total
