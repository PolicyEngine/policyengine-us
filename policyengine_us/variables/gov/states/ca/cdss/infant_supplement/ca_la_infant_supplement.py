from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.ca_foster_care_placement_type import (
    effective_placement,
    is_residential,
)
from policyengine_us.variables.gov.states.ca.cdss.infant_supplement._birth_month import (
    born_child_count,
    child_roster,
    unborn_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class ca_la_infant_supplement(Variable):
    value_type = float
    entity = Household
    definition_period = MONTH
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=WIC&sectionNum=11465.",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-123.pdf#page=2",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2020/I-10_20.pdf#page=3",
        "https://cdss.ca.gov/lettersnotices/EntRes/getinfo/acl/2016/16-50.pdf#page=3",
    )
    label = "California infant supplement"
    defined_for = StateCode.CA

    def formula(household, period, parameters):
        p = parameters(period).gov.states.ca.cdss.infant_supplement
        person = household.members
        is_in_group_home = is_residential(person, period, parameters)
        amount = where(is_in_group_home, p.amount.group_home, p.amount.base)

        first, second = co_resident_parent_indices(person, period.this_year)
        unborn = unborn_children(person, period, parameters)
        born_count = born_child_count(person, period, unborn)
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
        # With two reporting parents, claims beyond the born roster must
        # overlap. Count only the excess left after the two-link deduction.
        roster = child_roster(person, period) & ~unborn
        children = household.sum(roster)
        complete = (
            p.one_payment_per_child
            & (household.sum(eligible) == 2)
            & (household.max(born_count * eligible) <= children)
        )
        excess = max_(household.sum(paid_count * eligible) - children, 0) * complete
        same_rate = ~(
            household.any(eligible & is_in_group_home)
            & household.any(eligible & ~is_in_group_home)
        )
        # For different rates, identify each shared child and its custodian.
        # A parent reporting every child necessarily shares the other
        # parent's linked children, even if their own link is absent.
        all_children = eligible & (born_count == person.household.sum(roster))
        linked_parent = ((first >= 0) & eligible[first] & ~all_children[first]) | (
            (second >= 0) & eligible[second] & ~all_children[second]
        )
        all_count = person.household.sum(all_children)
        shared = (
            roster
            & ~shared_child
            & ((all_count == 2) | ((all_count == 1) & linked_parent))
        )
        # With one parent at each rate, each rate identifies a single ID.
        mixed = household.project((excess > 0) & ~same_rate)
        family_id = person.household.sum(person_id * eligible * ~is_in_group_home)
        group_id = person.household.sum(person_id * eligible * is_in_group_home)
        named = mixed & shared & (custodian_id != 0) & (family_id != group_id)
        deduction = where(
            is_in_group_home,
            person.household.sum(named & (custodian_id == family_id)),
            person.household.sum(named & (custodian_id == group_id)),
        )
        paid_count = max_(paid_count - deduction, 0)
        covered = person("ca_infant_supplement_plan_children", period)
        # ACIN I-10-20 p. 3 limits the base to one payment per child.
        # ACL 16-50 Q4 allows each qualifying SILP parent sharing custody
        # to receive the increase for their own approved plan.
        placement = effective_placement(person, period, parameters)
        silp = placement == placement.possible_values.SUPERVISED_INDEPENDENT_LIVING
        paid = eligible & (paid_count > 0)
        reported = person("own_children_in_household", period.this_year)
        incomplete = reported > linked_child_count(person, period.this_year)
        uncertain = person.household.any(paid & (is_in_group_home | incomplete))
        proven = household.project((excess > 0) & same_rate)
        plan_limit = where(silp & (~uncertain | proven), born_count, paid_count)
        covered_count = min_(max_(covered, 0), plan_limit)
        plan_rate = person("ca_infant_supplement_plan_rate", period)
        duplicate_base = excess * same_rate * household.max(amount * eligible)
        return (
            household.sum((amount * paid_count + plan_rate * covered_count) * eligible)
            - duplicate_base
        )
