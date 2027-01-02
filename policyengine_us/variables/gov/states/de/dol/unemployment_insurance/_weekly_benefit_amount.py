import numpy as np

from policyengine_us.variables.gov.states._ui_requalifying import read_at_claim_start


def weekly_benefit_amount(
    high_quarter_wages, second_high_quarter_wages, person, period, parameters
):
    """Delaware's weekly benefit amount for the wages of one record's two
    highest quarters.

    The minimum and maximum are those in force on the day the claimant's benefit year
    began. Without that day, they are the ones of December 31. In both years with a
    change since 2004 those covered most of the year.
    """
    two_quarter_wages = np.maximum(high_quarter_wages + second_high_quarter_wages, 0)

    def amount_on(q):
        p = q.gov.states.de.dol.unemployment_insurance.wba
        # 19 Del. C. § 3313(t): drop any fractional dollar, then apply the bounds.
        computed_amount = np.floor(two_quarter_wages / p.divisor)
        return np.clip(computed_amount, p.min_amount, p.max_amount)

    return np.where(
        person("unemployment_insurance_benefit_year_start_day", period) == 0,
        amount_on(parameters(f"{period.start.year}-12-31")),
        read_at_claim_start(person, period, parameters, "2004-01-01", amount_on),
    )
