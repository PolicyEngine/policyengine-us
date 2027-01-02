from policyengine_us.model_api import *


class va_ccsp_family_member(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.VA
    label = "Member of the Virginia CCSP family"
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=56"

    def formula(person, period, parameters):
        role = person("va_ccsp_family_role", period)
        return (person("age", period) < 18) | (
            role != role.possible_values.OUTSIDE_FAMILY
        )
