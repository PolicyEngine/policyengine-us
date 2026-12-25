from policyengine_us.model_api import *


class inferred_tax_unit_head(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Head inferred for an adult explicitly marked as a dependent"
    documentation = (
        "Set during household construction when a missing head flag is filled "
        "for an adult entered as a dependent. The adult cannot be their own "
        "qualifying person for head of household status."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/2#b_1_A"

    def formula(person, period, parameters):
        # An input-only variable would carry the marker into later years.
        return person.filled_array(False)
