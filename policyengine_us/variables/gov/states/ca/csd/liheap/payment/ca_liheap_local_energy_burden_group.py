from policyengine_us.model_api import *


class ca_liheap_local_energy_burden_group(Variable):
    """Energy burden group from the local service provider's priority plan.

    The state WPO payment table has four energy burden groups, but each local
    service provider sets the burden ranges in its own priority plan. Only the
    Madera plan was recovered; it is computed in ca_liheap_energy_burden_group.
    Elsewhere this input carries the provider's group. The default, group 1,
    adds nothing to the liquid fuel benefit.
    """

    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    default_value = 1
    label = "California LIHEAP energy burden group under the local priority plan"
    defined_for = StateCode.CA
    reference = (
        # PDF pages 200-201
        "https://www.csd.ca.gov/Shared%20Documents/2027-Final-LIHEAP-State-Plan.pdf#page=200",
        # PDF pages 14,221
        "https://www.csd.ca.gov/Shared%20Documents/2027-Final-LIHEAP-State-Plan.pdf#page=14",
    )
