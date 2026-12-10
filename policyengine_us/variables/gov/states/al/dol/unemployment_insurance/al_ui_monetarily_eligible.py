from policyengine_us.model_api import *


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
        base_period_cents = np.round(
            person("al_ui_base_period_wages", period).astype(np.float64) * 100
        )
        high_quarter_cents = np.round(
            person("al_ui_high_quarter_wages", period).astype(np.float64) * 100
        )
        meets_wage_multiple = (
            base_period_cents
            >= p.base_period_high_quarter_multiple * high_quarter_cents
        )
        has_weekly_benefit_amount = person("al_ui_weekly_benefit_amount", period) > 0
        return meets_wage_multiple & has_weekly_benefit_amount
