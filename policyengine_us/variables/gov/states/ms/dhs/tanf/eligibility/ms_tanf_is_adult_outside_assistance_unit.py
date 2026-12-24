from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


class ms_tanf_is_adult_outside_assistance_unit(Variable):
    value_type = bool
    entity = Person
    label = "Adult who lives with but is outside the Mississippi TANF assistance unit"
    definition_period = MONTH
    defined_for = StateCode.MS
    documentation = (
        "Whether this person is an adult who lives in an SPM unit with a TANF "
        "child but isn't in the TANF case: anyone other than the child's parent, "
        "or a parent who receives SSI. Grandparents, stepparents, unrelated "
        "partners and adult children are outside, pregnant or not. The resource "
        "test reads this to decide whether a household's property can count "
        "without a report. Family size and income still use the whole SPM unit. "
        "In a unit without a minor, a pregnant woman takes the child's place. "
        "A person whom a child's parent_1_id or parent_2_id names is that "
        "child's parent, and a stepparent so named is treated as a parent. For "
        "a child with neither id, the presumed parents are the members of the "
        "child's tax unit with own_children_in_household, or its head and "
        "spouse when the SPM unit supplies no parent ids for children and no "
        "own-child counts. The presumption fails for a person who has "
        "is_grandparent_raising_grandchild or is more than 50 years older than "
        "the oldest such child in the tax unit. So it treats a grandmother of 62 "
        "raising children of 5 and 14 as a parent unless that input is true, "
        "and does the same for a grandparent 50 years older or less. It treats a "
        "parent more than 50 years older, or on a separate tax return from the "
        "child, as outside. Parent ids settle each of these cases."
    )
    # PDF pages 112, 163, 402-403, 421
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=112"

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        is_student = person("is_in_secondary_school", year)
        minor = age < where(is_student, p.student, p.non_student)
        # is_person_demographic_tanf_eligible is also true for a pregnant adult.
        # She stands in for the child only when the unit has no minor.
        child = where(
            person.spm_unit.any(minor),
            minor,
            person("is_person_demographic_tanf_eligible", period),
        )
        linked_parent = linked_child_count(person, year, child) > 0
        # An own-child count doesn't say whose child is meant, so it needs the
        # same checks as the presumption that the head and spouse are the
        # parents. The age gap imputes a relationship, as in
        # mo_tanf_is_parent_of_dependent_child. It isn't law. The oldest child
        # is the right one to compare: a grandmother is still the parent of a
        # minor mother, however young the baby.
        child_has_ids = has_parent_ids(person, year)
        has_relationships = person.spm_unit.any(
            person("is_parent", year) | (child & child_has_ids)
        )
        may_be_parent = where(
            has_relationships,
            unlinked_parent(person, year),
            person("is_tax_unit_head_or_spouse", year),
        )
        # Without such a child, the gap is infinite.
        oldest_child = person.tax_unit.max(where(child & ~child_has_ids, age, -np.inf))
        presumed_parent = (
            may_be_parent
            & (age - oldest_child <= 50)
            & ~person("is_grandparent_raising_grandchild", year)
        )
        parent = linked_parent | presumed_parent
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        has_child = person.spm_unit.any(child)
        return has_child & ~child & (receives_ssi | ~parent)
