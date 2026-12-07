from policyengine_us.model_api import *


class medicaid_ltss_csra_resources_awaiting_transfer_cents(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS CSRA resources awaiting transfer (exact cents)"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional cent-exact integer override for "
        "medicaid_ltss_csra_resources_awaiting_transfer (in whole cents). "
        "Preserves exact-cent precision above PolicyEngine Core's $131,072 "
        "float32 ceiling (exact up to $21,474,836.47 in int32). Default -1 "
        "falls back to medicaid_ltss_csra_resources_awaiting_transfer."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_1"

    def formula(person, period, parameters):
        # A formula stops a one-month override from carrying into later months.
        return -1
