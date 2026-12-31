from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wages_left import infer_wages_left


class dc_ui_weekly_benefit_amount(Variable):
    documentation = """
    What the claim pays for a full week: the wages in the highest quarter
    divided by 26, rounded down to a whole dollar and held to the maximum (D.C.
    Code § 51-107(b) and (h)). It is $1 or $2 lower if the total is short of
    1.5 times the highest quarter by up to $35 or $70 (§ 51-107(c)(2)). For
    that comparison, wages in the highest quarter above the amount needed for
    the maximum are left out.

    A claimant who falls short of dc_ui_meets_requalifying_test can lose
    wages under the same section, so that claim uses the wages left, from
    dc_ui_high_quarter_wages_after_removal and
    dc_ui_base_period_wages_after_removal.
    """

    value_type = float
    entity = Person
    label = "District of Columbia UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "dc_ui_monetarily_eligible"
    reference = "https://code.dccouncil.gov/us/dc/council/code/sections/51-107"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.dc.does.unemployment_insurance
        # A claimant who falls short of the requalifying test keeps only some wages.
        meets_test = person("dc_ui_meets_requalifying_test", period)
        most_high_quarter = p.wba.max_amount * p.wba.divisor
        total_left, high_left, _ = infer_wages_left(
            person,
            period,
            "dc_ui_base_period_wages",
            "dc_ui_high_quarter_wages",
            "dc_ui_quarters_with_wages",
            gives_the_most=lambda high_quarter: high_quarter >= most_high_quarter,
        )
        high_quarter_wages = where(
            meets_test,
            person("dc_ui_high_quarter_wages", period),
            high_left,
        )
        base_period_wages = where(
            meets_test,
            person("dc_ui_base_period_wages", period),
            total_left,
        )
        # D.C. Code § 51-107(h) rounds the weekly benefit down.
        weekly_benefit = min_(
            np.floor(high_quarter_wages / p.wba.divisor), p.wba.max_amount
        )
        required_wages = p.eligibility.base_period_wages_multiplier * min_(
            high_quarter_wages, most_high_quarter
        )
        # Rounding to a millionth of a dollar removes float64 noise, so that wages
        # exactly at the multiple have no shortfall, as entered or grown.
        shortfall = max_(np.round(required_wages - base_period_wages, 6), 0)
        reduction = where(
            shortfall == 0,
            0,
            where(
                shortfall <= p.eligibility.small_shortfall_limit,
                p.eligibility.small_shortfall_reduction,
                p.eligibility.large_shortfall_reduction,
            ),
        )
        return max_(weekly_benefit - reduction, 0)
