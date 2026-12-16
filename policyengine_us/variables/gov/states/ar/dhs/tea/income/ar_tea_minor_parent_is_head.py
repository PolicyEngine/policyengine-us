from policyengine_us.model_api import *


class ar_tea_minor_parent_is_head(Variable):
    value_type = bool
    entity = Person
    label = "Arkansas TEA minor parent is head of household"
    documentation = (
        "The minor parent is legally married or lives independently without adult "
        "supervision with DHS approval. Supply this status directly for an approved "
        "independent arrangement or a marriage the household inputs do not show."
    )
    definition_period = MONTH
    reference = "https://humanservices.arkansas.gov/wp-content/uploads/TEA_MANUAL-10.1.24.pdf#page=22"
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        year = period.this_year
        married = (person.marital_unit.nb_persons() == 2) | person(
            "is_tax_unit_spouse", year
        )
        return person("is_child", year) & person("is_parent", year) & married
