from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.scca._payment import (
    nc_scca_payment_after_fee,
)
from policyengine_us.variables.gov.states.nc.ncdhhs.scca.nc_scca_level_of_care import (
    nc_scca_level_of_care,
)


class nc_scca_maximum_payment(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance Program maximum payment"
    unit = USD
    definition_period = MONTH
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=23"
    defined_for = "nc_scca_entry_eligible"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        rate = person("nc_scca_market_rate", period) * nc_scca_level_of_care(
            person, period, parameters
        )
        return nc_scca_payment_after_fee(spm_unit, period, rate)
