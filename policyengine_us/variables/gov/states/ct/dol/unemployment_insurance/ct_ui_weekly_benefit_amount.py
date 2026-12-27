from policyengine_us.model_api import *


class ct_ui_weekly_benefit_amount(Variable):
    """Connecticut total unemployment benefit rate under Conn. Gen. Stat.
    § 31-231a: one twenty-sixth of the average of the wages paid in the two
    highest base-period quarters (§ 31-231a(b)(1)), or of the highest
    quarter's wages for a construction worker (§ 31-231a(a)(1)), rounded to
    the next lower dollar and held between the minimum and maximum rates. The
    dependency allowance is not part of this rate (§ 31-234); it is computed
    in ct_ui_dependent_allowance. CT DOL's monetary determination reports a
    "weekly benefit amount" equal to this rate plus that allowance.

    The minimum and maximum are those in force on January 1 of the period.
    CT DOL applies each new minimum from January 1 ($45 from 2027). Under
    § 31-231a(b)(4)(A), any increase in the maximum takes effect on the first
    Sunday in October, and the maximum does not increase for benefit years
    beginning from the first Sunday in October 2024 until the first Sunday in
    October 2028. wba/max_amount.yaml keeps the true October dates, so the
    model applies an increase from the next calendar year's run: CT DOL gives
    a claimant whose uncapped rate is $730 and whose claim is effective on
    October 1, 2023 a $721 rate ("new claims effective on or after October 1,
    2023"), while the model gives $703 in a 2023 run and $721 in a separate
    2024 run.
    § 31-228 pays the rate "for the benefit year during which such week of
    unemployment occurs", so the rate does not change within a benefit year.
    """

    value_type = float
    entity = Person
    label = "Connecticut UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231a",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.wba
        return weekly_amount(person, period, p)


def weekly_amount(person, period, p):
    high_quarter_wages = person("ct_ui_high_quarter_wages", period)
    second_high_quarter_wages = person("ct_ui_second_high_quarter_wages", period)
    construction_worker = person("ct_ui_construction_worker", period)
    # § 31-231a(b)(1) averages the two highest quarters; § 31-231a(a)(1)
    # uses a construction worker's highest quarter alone.
    average_two_high_quarters = (high_quarter_wages + second_high_quarter_wages) / 2
    wage_basis = where(
        construction_worker, high_quarter_wages, average_two_high_quarters
    )
    # One twenty-sixth, rounded to the next lower dollar.
    unrounded_rate = max_(wage_basis, 0) / p.divisor
    rate = np.floor(unrounded_rate)
    # § 31-231a(a)(2)-(4), (b)(1)-(4): minimum and maximum rates.
    # Candidate: us-ct:ui-minimum-weekly-benefit-2024
    return min_(max_(rate, p.min_amount), p.max_amount)
