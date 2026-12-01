from policyengine_us.model_api import *


class nc_scca_cps_fee_income(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Verified monthly income for the NC SCCA fee after CPS closure"
    documentation = "Use the income collected at application and any verified reductions applicable to the service month. Leave unset if no income was collected at application."
    unit = USD
    default_value = -1
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=15"
