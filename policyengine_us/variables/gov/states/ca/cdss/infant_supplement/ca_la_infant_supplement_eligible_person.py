from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.infant_supplement._birth_month import (
    born_child_count,
    unborn_children,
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
        "Co-resident parent IDs identify children even without an annual "
        "count. Report any additional children in the annual total. Supply "
        "social_security_birth_month for births in the simulation year. "
        "The model uses birth_year, calculated from age when omitted."
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        foster_eligible = person("ca_foster_care_minor_dependent", period)
        unborn = unborn_children(person, period, parameters)
        return foster_eligible & (born_child_count(person, period, unborn) > 0)
