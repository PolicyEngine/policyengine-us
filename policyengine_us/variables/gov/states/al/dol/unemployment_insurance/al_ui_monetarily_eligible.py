from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_wage_records import evenly_divided_wages


class al_ui_monetarily_eligible(Variable):
    """Monetary eligibility under Ala. Code § 25-4-77(a)(6): base-period wages
    "equal to or exceeding one and one-half times" the wages of the highest
    base-period quarter, and a weekly benefit amount under § 25-4-72 (an
    amount above $44.50 before rounding).

    Section 25-4-77 has no separate count of quarters with wages. The
    Department of Workforce's FAQ says wages are needed in at least two
    base-period quarters; the statute's test gives the same result, since
    base-period wages of at least 1.5 times a positive high quarter leave
    wages outside that quarter. Wages are compared in whole cents.

    A claimant paid in a prior benefit year must also meet the subdivision's
    requalifying test, in al_ui_meets_requalifying_test.

    The direct wage inputs must also be capable of describing a real
    four-quarter base period. This is an input-consistency check, not an
    additional statutory eligibility test. In cents, the high quarter H
    must be positive; the second-high quarter S must satisfy 0 <= S <= H;
    H + S <= B because base-period wages B include both quarters; and
    B <= H + 3 * S because each of the other two quarters is no greater
    than the second-highest quarter. An even split can miss these limits by
    the cents that rounding each quarter explains.
    """

    value_type = bool
    entity = Person
    label = "Meets Alabama UI monetary eligibility rules"
    definition_period = YEAR
    defined_for = StateCode.AL
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-77",
        "https://alaleg.gov/code-of-alabama?section=25-4-72",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dol.unemployment_insurance.eligibility
        base = person("al_ui_base_period_wages", period)
        high = person("al_ui_high_quarter_wages", period)
        second = person("al_ui_second_high_quarter_wages", period)
        base_period_cents = np.round(base.astype(np.float64) * 100)
        high_quarter_cents = np.round(high.astype(np.float64) * 100)
        second_high_quarter_cents = np.round(second.astype(np.float64) * 100)
        wage_record_is_consistent = (
            (high_quarter_cents > 0)
            & (second_high_quarter_cents >= 0)
            & (second_high_quarter_cents <= high_quarter_cents)
            & (high_quarter_cents + second_high_quarter_cents <= base_period_cents)
            & (base_period_cents <= high_quarter_cents + 3 * second_high_quarter_cents)
        ) | evenly_divided_wages(base, high, second)
        meets_wage_multiple = (
            base_period_cents
            >= p.base_period_high_quarter_multiple * high_quarter_cents
        )
        has_weekly_benefit_amount = person("al_ui_weekly_benefit_amount", period) > 0
        return (
            wage_record_is_consistent
            & meets_wage_multiple
            & has_weekly_benefit_amount
            & person("al_ui_meets_requalifying_test", period)
        )
