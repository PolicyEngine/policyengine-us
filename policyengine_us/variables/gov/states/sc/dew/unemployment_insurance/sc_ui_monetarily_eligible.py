from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class sc_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the three base-period wage tests of S.C. Code
    § 41-27-310 and, if paid in an earlier benefit year, the § 41-35-50 test of
    wages from one employer since that year began
    (sc_ui_meets_requalifying_test). A claimant who fails any of them gets no
    benefits.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for South Carolina Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/code/t41c027.php",
        "https://www.scstatehouse.gov/code/t41c035.php",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.dew.unemployment_insurance.eligibility
        # Compare whole cents: float32 dollars can land on the wrong side of a limit.
        high_quarter = whole_cents(
            claim_wages(person)("sc_ui_high_quarter_wages", period)
        )
        base_period = whole_cents(
            claim_wages(person)("sc_ui_base_period_wages", period)
        )
        # § 41-27-310: all three requirements must be met. Positive wages
        # and the 1.5x high-quarter test imply wages in at least two quarters.
        meets_high_quarter = high_quarter >= whole_cents(p.min_high_quarter_wages)
        meets_base_period = base_period >= whole_cents(p.min_base_period_wages)
        meets_multiplier = reaches_multiple(
            base_period, p.base_period_wages_multiplier, high_quarter
        )
        # § 41-35-50: wages since an earlier paid benefit year began.
        meets_requalifying_test = person("sc_ui_meets_requalifying_test", period)
        return (
            meets_high_quarter
            & meets_base_period
            & meets_multiplier
            & meets_requalifying_test
        )
