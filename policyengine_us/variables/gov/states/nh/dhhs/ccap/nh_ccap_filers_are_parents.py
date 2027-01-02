from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.gov.states.nh.dhhs.ccap.eligibility.nh_ccap_student_earnings_unsettled import (
    _entered_or,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


class nh_ccap_filers_are_parents(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire CCAP filers are parents of all the eligible children"
    documentation = (
        "Whether every tax filer and spouse in the family is a parent of the "
        "eligible children. The rule leaves out the income of grandparents, "
        "caretaker relatives and guardians, unless they also apply for a child "
        "of their own, and a parent's partner who has no "
        "child in common with the parent isn't in the assistance group. When "
        "this is false, hours don't automatically round up or give full-time "
        "service in summer. The cost share still uses known group membership "
        "and income exclusions. A child's parent_1_id and "
        "parent_2_id settle who the parents are. The spouse of a child's only "
        "parent at home counts as a stepparent, and two filers who share a "
        "child count as parents of each other's children. If the ids name a "
        "dependent as a parent, this is false even when that parent's hours "
        "set the service level. It is also false when a child names one filer, "
        "the other parent id is blank, and a dependent on the return is within "
        "12 years of the filer's age. An unexplained own-child count can also "
        "indicate a missing parent. Without ids, this is false when somebody files "
        "apart from the child, when a grandparent is entered as raising a "
        "grandchild, and when a dependent on the child's return is old enough to "
        "be the child's parent. Otherwise the filers who claim the child count as "
        "its parents. An aunt, an uncle or a guardian needs the child's parent "
        "ids, which can name a parent who lives elsewhere."
    )
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        is_filer = person("is_tax_unit_head_or_spouse", year)
        filers = person.spm_unit.sum(is_filer)
        unit = spm_unit.members_entity_id
        age = person("age", year)
        named_row = np.full(person.count, -1)
        named_filers = np.zeros(person.count)
        names_dependent = np.zeros(person.count, dtype=bool)
        for parent in medicaid_parent_indices(person, year):
            is_at_home = (parent >= 0) & (unit[parent] == unit)
            named_row = np.where(is_at_home & is_filer[parent], parent, named_row)
            named_filers += is_at_home & is_filer[parent]
            names_dependent = names_dependent | (is_at_home & ~is_filer[parent])

        has_ids = has_parent_ids(person, year)
        open_slot = (
            has_ids
            & (named_filers == 1)
            & ((person("parent_1_id", year) == 0) | (person("parent_2_id", year) == 0))
        )
        first, second = co_resident_parent_indices(person, year)
        may_be_unnamed_parent = np.zeros(person.count, dtype=bool)
        # A count already explained by another child's links adds no evidence.
        own = person("own_children_in_household", year)
        unexplained = own > linked_child_count(person, year)

        # Without ids, a dependent on the child's return who is 13 to 50 years older
        # than the child may be the child's parent. Not parameterized because this
        # is an imputation rather than a policy rule.
        MIN_YEARS_OLDER = 13
        MAX_YEARS_OLDER = 50
        raises_grandchild = person("is_grandparent_raising_grandchild", year)
        may_have_other_parent = person.tax_unit.any(raises_grandchild)
        for member in group_member_indices(person.tax_unit):
            years_older = age[member] - age
            dependent = (member >= 0) & ~is_filer[member]
            possible_age = (years_older >= MIN_YEARS_OLDER) & (
                years_older <= MAX_YEARS_OLDER
            )
            may_have_other_parent |= dependent & possible_age
            close_to_filer = (
                possible_age
                & (np.abs(age[member] - age[named_row]) < PARENT_AGE_GAP)
                & (first[member] != named_row)
                & (second[member] != named_row)
            )
            counted = unexplained[member] & (years_older >= PARENT_AGE_GAP)
            may_be_unnamed_parent |= dependent & (
                (open_slot & close_to_filer) | ((open_slot | ~has_ids) & counted)
            )
        claiming_filers = person.tax_unit.sum(is_filer) * ~may_have_other_parent
        parents = where(has_ids, named_filers, claiming_filers)

        # He-C 6910.07(j): adults who share a child are one family with the other
        # children of either, so one parent among them is enough.
        adult = _entered_or(person, "is_adult", year, age >= 18)
        is_shared_child = ~adult & person("is_child", year) & (named_filers == filers)
        needed = where(person.spm_unit.any(is_shared_child), min_(filers, 1), filers)
        is_eligible_child = person("nh_ccap_eligible_child", period)
        return ~spm_unit.any(
            is_eligible_child
            & ((parents < needed) | names_dependent | may_be_unnamed_parent)
        )
