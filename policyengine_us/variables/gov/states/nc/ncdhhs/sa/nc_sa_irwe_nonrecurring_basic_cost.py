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
        "items and services with one-time payments in the modeled month. For each "
        "payment, use the lower of its basic cost and the amount the person paid. "
        "Add the verified amounts before subtracting reimbursements or business "
        "expenses. Unverified amounts contribute zero."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=186"

    def formula(person, period, parameters):
        return person.empty_array()
