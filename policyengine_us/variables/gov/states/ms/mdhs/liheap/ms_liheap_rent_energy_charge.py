from policyengine_us.model_api import *


class ms_liheap_rent_energy_charge(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Mississippi LIHEAP energy charge itemized in the rent"
    documentation = (
        "Annual energy-related costs included in the rent, as itemized in the "
        "lease agreement or the Landlord Verification Form. Used when "
        "heat_expense_included_in_rent is true. From 2026, when it is false, "
        "an unsubsidized household with a bill for a named heating fuel other "
        "than electricity and no separate electric bill also uses this charge "
        "as electricity. Zero means the lease or form states no amount."
    )
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000693c.pdf#page=24"
