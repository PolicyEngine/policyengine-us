from policyengine_us.model_api import *


class mn_msa_is_displaced_by_disaster(Variable):
    value_type = bool
    entity = Person
    label = "Displaced by a presidential disaster declaration for Minnesota Supplemental Aid"
    documentation = (
        "The person moved into another home because of a presidential "
        "disaster declaration. Enter this for the displaced person only."
    )
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/county_access/documents/pub/mndhs-073585.pdf#page=4"
