from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.infant_supplement._birth_month import (
    unborn_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ca_la_infant_supplement(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-123.pdf#page=2",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2020/I-10_20.pdf#page=3",
    )
    label = "California infant supplement"
    defined_for = StateCode.CA

    def formula(household, period, parameters):
        p = parameters(period).gov.states.ca.cdss.infant_supplement
        person = household.members
        is_in_group_home = person("is_in_foster_care_group_home", period)
        amount = where(is_in_group_home, p.amount.group_home, p.amount.base)
        own_children = person("own_children_in_household", period.this_year)

        first, second = co_resident_parent_indices(person, period.this_year)
        unborn = unborn_children(person, period, parameters)
        unborn_parents = np.concatenate((first[unborn], second[unborn]))
        unborn_count = np.bincount(
            unborn_parents[unborn_parents >= 0], minlength=person.count
        )
        born_count = max_(own_children - unborn_count, 0)
        eligible = person("ca_la_infant_supplement_eligible_person", period) & (
            born_count > 0
        )

        shared_child = (
            p.one_payment_per_child
            & ~unborn
            & (first >= 0)
            & (second >= 0)
            & eligible[first]
            & eligible[second]
        )
        custodian_id = person("ca_infant_supplement_primary_custody_parent_id", period)
        person_id = person("person_id", period.this_year)
        second_has_custody = (custodian_id != 0) & (custodian_id == person_id[second])
        duplicate_parent = where(second_has_custody, first, second)
        duplicate_count = np.bincount(
            duplicate_parent[shared_child], minlength=person.count
        )
        paid_count = max_(born_count - duplicate_count, 0)
        return household.sum(amount * paid_count * eligible)
