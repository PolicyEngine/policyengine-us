from policyengine_us.model_api import *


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
        high_quarter_wages = person("id_ui_high_quarter_wages", period)
        base_period_wages = person("id_ui_base_period_wages", period)
        return (
            (high_quarter_wages >= p.minimum_high_quarter_wages)
            & (
                base_period_wages
                >= p.base_period_high_quarter_multiplier * high_quarter_wages
            )
            & person("id_ui_meets_requalifying_test", period)
        )
