from policyengine_us.model_api import *
from policyengine_us.tools.sparse_overrides import with_reported_value


class hud_voucher_bedrooms(Variable):
    value_type = int
    entity = Household
    label = "Bedrooms authorized by the housing choice voucher"
    documentation = (
        "Family unit size determined under the public housing agency's subsidy "
        "standards. Defaults to the dwelling size when the voucher is unreported."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/24/982.505#c_1"

    def formula(household, period, parameters):
        return with_reported_value(
            household, period, "hud_voucher_bedrooms", household("bedrooms", period)
        )
