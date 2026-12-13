from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_living_arrangement import (
    NEAABDLivingArrangement,
)


class ne_aabd_alternate_living_arrangement(Variable):
    value_type = Enum
    entity = Person
    label = "Nebraska AABD alternate living arrangement"
    documentation = (
        "For board and room, report each resident's charge as rent, excluding "
        "personal needs. If the resident lives in a medical treatment facility, "
        "AABD counts only personal needs because SSI does not identify partial "
        "Medicaid payments."
    )
    definition_period = MONTH
    defined_for = StateCode.NE
    possible_values = NEAABDLivingArrangement
    default_value = NEAABDLivingArrangement.INDEPENDENT
    reference = "https://dhhs.ne.gov/Documents/469-000-211.pdf"
