from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.scca._payment import (
    nc_scca_payment_after_fee,
)


class nc_scca(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina Subsidized Child Care Assistance Program"
    unit = USD
    definition_period = MONTH
    defined_for = "nc_scca_entry_eligible"

    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-9-CN4-25-Recipient-Choice-and-Voucher-Procedures-BLACK.pdf#page=6",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-16-BLACK-CN-26-05-Payment-Policies.pdf#page=5",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        market_rate = person("nc_scca_market_rate", period)
        bill = person("pre_subsidy_childcare_expenses", period)
        payment = nc_scca_payment_after_fee(
            spm_unit, period, min_(max_(bill, 0), market_rate)
        )
        maximum_payment = spm_unit("nc_scca_maximum_payment", period)
        return min_(payment, maximum_payment)
