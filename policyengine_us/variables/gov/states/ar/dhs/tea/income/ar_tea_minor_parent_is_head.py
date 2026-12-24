from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    under_age_limit,
)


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
        return minor_parent(person, period, parameters) & married(person, period)

    def formula_2015_01_01(person, period, parameters):
        # Only a married person files separately. A return with an adult filer
        # says nothing about a minor's own marriage. The federal parameters
        # behind filing status are complete from 2015.
        year = period.this_year
        status = person.tax_unit("filing_status", year)
        filer = person("is_tax_unit_head_or_spouse", year)
        files_separately = (status == status.possible_values.SEPARATE) & (
            filer | ~person.tax_unit.any(filer)
        )
        return minor_parent(person, period, parameters) & (
            married(person, period) | files_separately
        )


def minor_parent(person, period, parameters):
    p = parameters(period).gov.states.ar.dhs.tea.eligibility
    return under_age_limit(person, period, p.child_age_limit) & person(
        "is_parent", period.this_year
    )


def married(person, period):
    return (person.marital_unit.nb_persons() == 2) | person(
        "is_tax_unit_spouse", period.this_year
    )
