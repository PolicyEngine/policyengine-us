from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.infant_supplement._birth_month import (
    unborn_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class ca_la_infant_supplement_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-123.pdf#page=2",
    )
    label = "Eligible for the California infant supplement"
    documentation = (
        "To identify a child included in the annual own-child count before "
        "birth, supply the child's co-resident parent IDs and birth month "
        "(social_security_birth_month) for the simulation year. The model "
        "uses birth_year, calculated from age when no birth year is supplied."
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        foster_eligible = person("ca_foster_care_minor_dependent", period)
        own_children = person("own_children_in_household", period.this_year)
        unborn = unborn_children(person, period, parameters)
        unborn_count = linked_child_count(person, period.this_year, unborn)
        return foster_eligible & (own_children > unborn_count)
