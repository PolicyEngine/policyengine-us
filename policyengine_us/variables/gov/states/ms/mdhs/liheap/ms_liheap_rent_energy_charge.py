from policyengine_us.model_api import *


class ms_liheap_rent_energy_charge(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Mississippi LIHEAP energy charge itemized in the rent"
    documentation = (
        "Annual energy-related costs included in the rent, as itemized in the "
        "lease agreement or the Landlord Verification Form. Read only when "
        "heat_expense_included_in_rent is true. Zero means the lease or form "
        "states no amount."
    )
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000693c.pdf#page=24"
