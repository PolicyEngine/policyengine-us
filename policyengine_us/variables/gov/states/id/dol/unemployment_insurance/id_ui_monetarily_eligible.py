from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages
from policyengine_us.variables.gov.states._ui_wage_records import (
    reaches_multiple,
    whole_cents,
)


class id_ui_monetarily_eligible(Variable):
    documentation = """
    Whether a claimant meets the base-period wage tests of Idaho Code
    § 72-1367(1) and, if paid in the prior benefit year, the § 72-1366(16) pay
    test for a later one (id_ui_meets_requalifying_test). The law makes the
    pay test a personal eligibility condition, not a monetary one. The model
    applies it here because it bars every payment.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Idaho Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1366/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance.eligibility
        # Compare whole cents: float32 dollars can land on the wrong side of a limit.
        high_quarter_cents = whole_cents(
            claim_wages(person)("id_ui_high_quarter_wages", period)
        )
        base_period_cents = whole_cents(
            claim_wages(person)("id_ui_base_period_wages", period)
        )
        return (
            (high_quarter_cents >= whole_cents(p.minimum_high_quarter_wages))
            & reaches_multiple(
                base_period_cents,
                p.base_period_high_quarter_multiplier,
                high_quarter_cents,
            )
            & person("id_ui_meets_requalifying_test", period)
        )
