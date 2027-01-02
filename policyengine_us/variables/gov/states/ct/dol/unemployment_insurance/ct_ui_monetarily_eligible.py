from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import evenly_divided_wages


class ct_ui_monetarily_eligible(Variable):
    documentation = """
    Connecticut UI monetary eligibility under Conn. Gen. Stat.
    § 31-235(a)(3): base-period wages of at least forty times the total
    unemployment benefit rate, after that rate's minimum and maximum. With the
    2026 minimum rate of $44, no claimant qualifies with less than $1,760;
    with the 2027 minimum of $45, less than $1,800.

    A claimant paid in an earlier benefit year must also meet the
    § 31-236(a)(8) test of wages paid since that year began
    (ct_ui_meets_requalifying_test). The statute sets that test apart from
    monetary eligibility. The model joins the two here, because a claimant who
    fails either one is paid nothing.

    The formula also checks that the wage inputs could describe a real base
    period. This is an input-consistency check, not a statutory eligibility
    test. In integer cents, the high quarter H must be positive because a
    claimant with positive base-period wages must have a positive highest
    quarter; the second-highest quarter S must satisfy 0 <= S <= H by its
    definition; H + S <= B because base-period wages B include both quarters;
    and B <= H + 3 * S because each of the other two quarters is no greater
    than the second-highest quarter. These identities also apply to
    construction workers, whose rate uses H alone under § 31-231a(a)(1),
    because S is still a quarter in the same base period. An even split can
    miss these limits by the cents that rounding each quarter explains.

    The test applies to Connecticut residents (defined_for StateCode.CT) and
    treats them as Connecticut claimants. Interstate claims are not modeled:
    a nonresident whose service was localized in Connecticut
    (§ 31-222(a)(2)) and who claims against Connecticut gets no Connecticut
    benefit, and a resident whose claim lies against another state is still
    tested here.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Connecticut unemployment insurance"
    definition_period = YEAR
    defined_for = StateCode.CT
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-235",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-236",
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance.eligibility
        base_period_wages = claim_wages(person)("ct_ui_base_period_wages", period)
        high_quarter_wages = claim_wages(person)("ct_ui_high_quarter_wages", period)
        second_high_quarter_wages = claim_wages(person)(
            "ct_ui_second_high_quarter_wages", period
        )
        weekly_benefit_amount = person("ct_ui_weekly_benefit_amount", period)
        required_wages = p.base_period_wages_multiple * weekly_benefit_amount

        # Compare the three inputs as integer cents. The input variables use
        # float32 dollars, whose direct comparisons can move a cent boundary.
        def cents(amount):
            return np.rint(amount.astype(np.float64) * 100).astype(np.int64)

        high = cents(high_quarter_wages)
        second = cents(second_high_quarter_wages)
        base = cents(base_period_wages)
        wages_are_consistent = (
            (high > 0)
            & (second >= 0)
            & (second <= high)
            & (high + second <= base)
            & (base <= high + 3 * second)
        ) | evenly_divided_wages(
            base_period_wages, high_quarter_wages, second_high_quarter_wages
        )
        return (
            wages_are_consistent
            & (base_period_wages >= required_wages)
            & person("ct_ui_meets_requalifying_test", period)
        )
