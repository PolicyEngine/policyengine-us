from policyengine_us.model_api import *


class medicaid_ltss_couple_countable_resources_at_first_institutionalization_cents(
    Variable
):
    value_type = int
    entity = Person
    label = (
        "Medicaid LTSS couple countable resources at first institutionalization "
        "(exact cents)"
    )
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional cent-exact signed 32-bit integer override for "
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization "
        "(in whole cents; e.g., 30000010 represents $300,000.10, exact up to "
        "$21,474,836.47 in int32). Preserves exact-cent 50% CSRA snapshot "
        "precision above PolicyEngine Core's $131,072 float32 ceiling in "
        "medicaid_ltss_csra and medicaid_ltss_csra_resource_eligible. "
        "Default -1 each month falls back to "
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5#c_1"

    def formula(person, period, parameters):
        # A formula stops a one-month override from carrying into later months.
        return -1
