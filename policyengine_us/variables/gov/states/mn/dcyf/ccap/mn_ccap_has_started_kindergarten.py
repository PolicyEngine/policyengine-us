from policyengine_us.model_api import *


class mn_ccap_has_started_kindergarten(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota CCAP child has started kindergarten"
    documentation = (
        "Override the annual K-12 school proxy with the child's monthly status."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=272"

    def formula(person, period, parameters):
        return person("is_in_k12_school", period.this_year) | person(
            "is_adult", period.this_year
        )
