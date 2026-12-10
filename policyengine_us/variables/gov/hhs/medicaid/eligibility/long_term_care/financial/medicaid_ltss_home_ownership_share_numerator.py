from policyengine_us.model_api import *


class medicaid_ltss_home_ownership_share_numerator(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS home ownership share numerator (exact rational)"
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional exact integer numerator paired with "
        "medicaid_ltss_home_ownership_share_denominator to specify a "
        "fractional or high-precision decimal home ownership share "
        "(e.g., 47/65, 41/44, or 9385593/10000000) evaluated with exact "
        "rational arithmetic (no float32 precision loss or rounding) in "
        "medicaid_ltss_home_equity_eligible. PolicyEngine Core stores "
        "integer variables as signed 32-bit integers (int32), so callers "
        "must supply reduced integers satisfying "
        "0 <= numerator <= denominator <= 2,147,483,647 (2^31 - 1). "
        "Active when numerator >= 0 and denominator > 0; default -1 falls "
        "back to medicaid_ltss_home_ownership_share. Carries forward across "
        "months like medicaid_ltss_home_market_value unless superseded by a "
        "newer medicaid_ltss_home_ownership_share input or explicitly cleared."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396p#f"
