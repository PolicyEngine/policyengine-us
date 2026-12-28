from policyengine_us.model_api import *


class nc_sa_irwe_nonrecurring_basic_cost(Variable):
    value_type = float
    entity = Person
    label = "Verified basic cost of one-time North Carolina SA work expenses"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NC
    documentation = (
        "Verified standard charge in the person's community for impairment-related "
        "items and services with one-time payments in the modeled month. For multiple "
        "items in this category, supply nc_sa_irwe_verified_net_cost for all "
        "items instead. Unverified amounts contribute zero."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=186"

    def formula(person, period, parameters):
        return person.empty_array()
