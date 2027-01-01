from policyengine_us.model_api import *


class mn_homestead_credit_refund_co_occupant_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota Homestead Credit Refund co-occupant income"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    documentation = (
        "Enter the Worksheet 5 total once on the claimant’s Form M1PR line 5, "
        "including qualifying co-occupants who file separately. Exclude renters, "
        "boarders, dependents and parents who are not co-owners."
    )
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2026-06/m1pr-inst-25.pdf#page=7",
        "https://www.revenue.state.mn.us/sites/default/files/2026-06/m1pr-25.pdf",
    )
