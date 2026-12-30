import numpy as np

from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start
from policyengine_us.variables.gov.states._ui_wage_records import whole_cents


def weekly_benefit_amount(high_quarter_wages, person, period, parameters):
    """South Dakota's weekly benefit amount for one highest quarter's wages.

    The minimum and maximum are those in force on the day the claimant's benefit year
    began. The amount stays the same for that whole year (SDCL § 61-1-1(19)).
    """

    def amount_on(q):
        p = q.gov.states.sd.dlr.unemployment_insurance.wba
        # Work in whole cents before dividing and rounding down.
        amount = np.floor(whole_cents(high_quarter_wages) / (p.divisor * 100))
        return np.clip(amount, p.min_amount, p.max_amount)

    return read_at_claim_start(
        person, period, parameters, f"{FIRST_MODELED_YEAR}-01-01", amount_on
    )
