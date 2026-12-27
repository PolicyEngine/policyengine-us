from policyengine_us.model_api import *


class nc_sa_irwe_verified_net_cost(Variable):
    value_type = float
    entity = Person
    label = "Verified net impairment-related work expenses for North Carolina SA"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NC
    default_value = -1
    documentation = (
        "For multiple items, report the combined recurring and one-time net "
        "cost paid this month. For each verified item, take the lesser of the "
        "payment and basic cost, subtract reimbursements and amounts deducted "
        "as business expenses for that item, and floor at zero before summing. "
        "This total replaces both transaction calculations, even when zero. "
        "The total counts only when medicaid_ltss_irwe_working_when_paid is true. "
        "The default -1 uses the individual recurring and one-time inputs."
    )
    reference = "https://policies.ncdhhs.gov/wp-content/uploads/Special-Assistance-Manual-Rev-June-2026.pdf#page=187"

    def formula(person, period, parameters):
        return -1
