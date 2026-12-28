from policyengine_us.model_api import *


class nm_works_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Is the responsible payee for the New Mexico Works benefit group"
    definition_period = MONTH
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0100.html"
    defined_for = StateCode.NM
    documentation = (
        "Set this for the responsible case head when known. Otherwise use the "
        "household head in the SPM unit, or its oldest member if no head is present."
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        is_head = person("is_household_head", period)
        age = person("age_in_month", period)
        candidate = is_head | ~spm_unit.any(is_head)
        return person.get_rank(spm_unit, -age, condition=candidate) == 0
