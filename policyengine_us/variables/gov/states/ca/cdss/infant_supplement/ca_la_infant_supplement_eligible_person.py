from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.ca_foster_care_minor_dependent import (
    dependent_status,
)
from policyengine_us.variables.gov.states.ca.ca_foster_care_placement_type import (
    effective_placement,
    allows_dependent_payment,
)
from policyengine_us.variables.gov.states.ca.cdss.infant_supplement._birth_month import (
    born_child_count,
    unborn_children,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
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
        "count. Include additional children in own_children_in_household. "
        "Enter birth_year (otherwise inferred from age) and "
        "social_security_birth_month (1 to 12) to start in the birth month. "
        "Zero leaves the month unknown. If the roster cannot prove sharing, "
        "enter parent_1_id and parent_2_id on each shared child. Set "
        "ca_infant_supplement_primary_custody_parent_id on the child to "
        "the custodian's person_id to select the rate. With both links, "
        "the first parent supplies the default rate."
    )
    defined_for = StateCode.CA

    def formula(person, period, parameters):
        placement = effective_placement(person, period, parameters)
        types = placement.possible_values
        ca = parameters(period).gov.states.ca
        dependent = dependent_status(person, period, parameters)
        foster_eligible = dependent & allows_dependent_payment(
            placement, ca.cdss.infant_supplement.arc_eligible
        )
        kin_gap = (placement == types.KIN_GAP) | (
            placement == types.KIN_GAP_WHOLE_FAMILY_FOSTER_HOME
        )
        eligible = foster_eligible
        if kin_gap.any():
            under_limit = (
                each_age_in_month(person, period) < ca.foster_care.age_threshold
            )
            eligible = eligible | (under_limit & kin_gap)
        unborn = unborn_children(person, period, parameters)
        return eligible & (born_child_count(person, period, unborn) > 0)
