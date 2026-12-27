from policyengine_us.model_api import *


class medicaid_ltss_home_market_value_cents(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS home fair market value (exact cents)"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional cent-exact signed 32-bit integer override for "
        "medicaid_ltss_home_market_value (in whole cents; e.g., 75200001 "
        "represents $752,000.01, exact up to $21,474,836.47 in int32). "
        "Preserves exact-cent precision above PolicyEngine Core's $131,072 "
        "float32 ceiling in medicaid_ltss_home_equity_eligible. Default -1 "
        "each month falls back to medicaid_ltss_home_market_value."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396p#f"

    def formula(person, period, parameters):
        # A formula stops a one-month override from carrying into later months.
        return -1
