from policyengine_us.model_api import *


class ms_liheap_rent_energy_intakes(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = YEAR
    label = "Mississippi LIHEAP intakes for energy included in the rent"
    documentation = (
        "Number of LIHEAP intakes in the program year for a household whose "
        "energy cost is included in the rent and whose lease or Landlord "
        "Verification Form states no energy amount. The default of one counts "
        "the application itself as the single intake."
    )
    defined_for = StateCode.MS
    default_value = 1
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000693c.pdf#page=24"
