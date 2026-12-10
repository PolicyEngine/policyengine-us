from policyengine_us.model_api import *


class medicaid_ltss_home_ownership_share_denominator(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS home ownership share denominator (exact rational)"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Optional positive integer denominator paired with "
        "medicaid_ltss_home_ownership_share_numerator to specify an exact "
        "rational home ownership share evaluated without floating-point "
        "rounding. PolicyEngine Core stores integer variables as signed "
        "32-bit integers (int32), so callers must supply reduced integers "
        "satisfying 0 <= numerator <= denominator <= 2,147,483,647 "
        "(2^31 - 1). Active when numerator >= 0 and denominator > 0. Carries "
        "forward across months like medicaid_ltss_home_market_value unless "
        "superseded by a newer medicaid_ltss_home_ownership_share input or "
        "explicitly cleared."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396p#f"
