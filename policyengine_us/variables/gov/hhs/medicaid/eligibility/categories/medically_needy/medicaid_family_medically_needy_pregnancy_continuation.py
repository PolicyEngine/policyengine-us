from policyengine_us.model_api import *


class medicaid_family_medically_needy_pregnancy_continuation(Variable):
    entity = Person
    value_type = bool
    label = "Previously established family medically needy pregnancy protection"
    definition_period = MONTH
    documentation = (
        "Report months still protected following qualification during an "
        "earlier pregnancy, including across years. Postpartum days alone do "
        "not establish prior coverage."
    )
    reference = "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=16"

    def formula(person, period, parameters):
        return False
