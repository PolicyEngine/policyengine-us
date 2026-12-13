from policyengine_us.model_api import *


class nv_ui_weekly_payable(Variable):
    """Nevada UI benefit payable for each week of unemployment. NRS 612.350
    pays the weekly benefit amount less 66 2/3 percent of the remuneration
    payable for the week, computed to the next lower multiple of $1.
    NRS 612.185(1) deems a person in a week of less than full-time work
    unemployed only if that remuneration is less than 1 1/2 times the weekly
    benefit amount, so no benefit is payable at or above that level.

    The reduction rate is stored as an exact ratio (2/3 from January 1, 2022;
    3/4 before) and the reduction is computed in float64. The weekly benefit
    amount is a whole dollar, so subtracting the reduction rounded up to a
    whole dollar equals flooring the benefit after the reduction. The result
    applies to the representative week that nv_ui_gross_weekly_earnings
    describes; nv_ui multiplies it by weeks_unemployed bounded to 0-52.
    """

    value_type = float
    entity = Person
    label = "Nevada UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "nv_ui_monetarily_eligible"
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec185",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec350",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.partial
        weekly_benefit_amount = person("nv_ui_weekly_benefit_amount", period)
        weekly_earnings = max_(person("nv_ui_gross_weekly_earnings", period), 0)
        # float64 keeps a sub-cent excess over a whole-dollar reduction that
        # float32 rounding would lose before the floor.
        earnings_reduction = (
            weekly_earnings.astype(np.float64)
            * p.reduction_rate.numerator
            / p.reduction_rate.denominator
        )
        benefit = max_(weekly_benefit_amount - np.ceil(earnings_reduction), 0)
        # Candidate: us-nv:ui-partial-earnings-limit
        is_unemployed = (
            weekly_earnings < p.earnings_limit_multiple * weekly_benefit_amount
        )
        return where(is_unemployed, benefit, 0)
