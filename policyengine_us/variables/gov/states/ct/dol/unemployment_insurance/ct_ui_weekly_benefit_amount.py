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
    The minimum changes on January 1 ($45 from 2027). The maximum rises on
    the first Sunday in October (§ 31-231a(b)(4)) and wba/max_amount.yaml
    keeps those true dates, so a claim effective on or after an October
    increase gets the prior maximum until the next calendar year: a claimant
    whose uncapped rate is $730 and whose claim is effective on October 1,
    2023 has a $721 rate under CT DOL's notice ("new claims effective on or
    after October 1, 2023"), but a 2023 run gives $703 and a 2024 run $721.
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
