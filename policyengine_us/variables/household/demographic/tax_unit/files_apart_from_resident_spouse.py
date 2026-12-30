from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)
from policyengine_us.variables.household.demographic.tax_unit.surviving_spouse_eligible import (
    shares_marital_unit_with_spouse,
)


class files_apart_from_resident_spouse(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Filer lives with a spouse who files another return"
    documentation = """
    The tax unit head and spouse share a household and a two-person marital
    unit, file in different tax units and neither reports separation or a
    decree. If the spouses lived apart all year, set marital_unit_lived_apart
    on their marital unit to true. If the spouse moved out and lived elsewhere
    throughout the last six months, set
    eitc_spouses_lived_apart_last_six_months on this return to true.
    """
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/2",
        "https://www.law.cornell.edu/uscode/text/26/7703",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        own_row = np.arange(person.count)
        tax_units = person.tax_unit.reference_entity.members_entity_id
        households = person.household.reference_entity.members_entity_id
        apart = (
            person("is_separated", period)
            | person("is_separated_under_decree", period)
            | person.marital_unit("marital_unit_lived_apart", period)
        )
        resident_spouse = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(person.marital_unit):
            resident_spouse |= (
                (other >= 0)
                & (other != own_row)
                & (tax_units[other] != tax_units)
                & (households[other] == households)
                & ~apart[other]
            )
        married_head = (
            person("is_tax_unit_head", period)
            & shares_marital_unit_with_spouse(person, period)
            & resident_spouse
            & ~apart
        )
        lived_apart = tax_unit("eitc_spouses_lived_apart_last_six_months", period)
        return tax_unit.any(married_head) & ~lived_apart
