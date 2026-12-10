from policyengine_us.model_api import *


class medicaid_ltss_countable_resources_cents(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS countable resources (exact cents)"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional cent-exact integer override for "
        "medicaid_ltss_countable_resources (in whole cents; e.g., 16266001 "
        "represents $162,660.01). Because PolicyEngine Core stores float "
        "currency variables as 32-bit floats whose unit in the last place "
        "exceeds $0.01 at $131,072 and above, callers evaluating exact-cent "
        "boundaries above $131,072 may supply whole cents here (exact up to "
        "$21,474,836.47 in int32). Default -1 falls back to "
        "medicaid_ltss_countable_resources."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_2"

    def formula(person, period, parameters):
        # A formula stops a one-month override from carrying into later months.
        return -1
