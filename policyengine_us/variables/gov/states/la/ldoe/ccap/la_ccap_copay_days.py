from policyengine_us.model_api import *


class la_ccap_copay_days(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Louisiana CCAP daily-to-monthly copay multiplier"
    unit = "day"
    # PDF pages 1, 42-44.
    reference = "https://doe.louisiana.gov/docs/default-source/early-childhood/approved-2025-2027-ccdf-state-plan.pdf#page=42"
    defined_for = "la_ccap_eligible_child"

    def formula(person, period, parameters):
        return person("la_ccap_monthly_days", period)

    def formula_2024_10_01(person, period, parameters):
        multiplier = parameters(period).gov.states.la.ldoe.ccap.copay.monthly_multiplier
        in_care = person("la_ccap_monthly_days", period) > 0
        return where(in_care, multiplier, 0)
