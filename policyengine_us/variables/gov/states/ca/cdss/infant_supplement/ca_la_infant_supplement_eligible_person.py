from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.ca_foster_care_placement_type import (
    effective_placement,
    allows_dependent_payment,
)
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
        "count. Enter both parent IDs on the same child to identify overlap. "
        "Equal counts alone cannot establish shared children. The primary "
        "custodian ID selects the base rate and cannot establish a second "
        "plan. Report any additional children in the annual total. Supply "
        "social_security_birth_month for births in the simulation year. "
        "The model uses birth_year, calculated from age when omitted."
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        placement = effective_placement(person, period, parameters)
        types = placement.possible_values
        ca = parameters(period).gov.states.ca
        dependent = person("ca_foster_care_minor_dependent", period)
        foster_eligible = dependent & allows_dependent_payment(
            placement, ca.cdss.infant_supplement.arc_eligible
        )
        kin_gap = (placement == types.KIN_GAP) | (
            placement == types.KIN_GAP_WHOLE_FAMILY_FOSTER_HOME
        )
        eligible = foster_eligible
        if kin_gap.any():
            under_limit = person("age_in_month", period) < ca.foster_care.age_threshold
            eligible = eligible | (under_limit & kin_gap)
        unborn = unborn_children(person, period, parameters)
        return eligible & (born_child_count(person, period, unborn) > 0)
