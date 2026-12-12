from policyengine_us.model_api import *


class ga_snap_actual_utility_payer_share(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = "/1"
    label = "Share of the Georgia SNAP actual utility bill paid by this person"
    documentation = (
        "Share billed to or paid by this member. Only the share assigned "
        "to an ineligible member reduces the assistance unit's deduction."
    )
    defined_for = StateCode.GA
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/snap/3635/",
        "https://www.law.cornell.edu/cfr/text/7/273.11#c_2_iii",
    )
