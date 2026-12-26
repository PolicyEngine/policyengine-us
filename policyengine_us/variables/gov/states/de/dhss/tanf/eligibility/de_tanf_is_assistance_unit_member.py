from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)

# This gap in age stands in for a relationship that wasn't entered. It isn't a
# rule of the manual.
PARENT_AGE_GAP = 12


def may_have_child_in_family(person, period, age):
    """Whether somebody in the family could be each person's own child.

    True when somebody is at least 12 years younger, unless the entries show
    that the two are siblings or name both parents of the younger one. Two
    people are siblings when they share a parent id, or when somebody at least
    12 years older than both has an own_children_in_household that covers
    everybody at least 12 years younger than that person.
    """
    year = period.this_year
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    members = list(group_member_indices(person.spm_unit))
    younger = sum(
        (other >= 0) & (age - age[other] >= PARENT_AGE_GAP) for other in members
    )
    counts_all = person("own_children_in_household", year) >= younger
    may_be_parent = np.zeros(person.count, dtype=bool)
    counted_as_child = np.zeros(person.count, dtype=bool)
    for other in members:
        shares_parent = (
            (parent_1 != 0)
            & ((parent_1 == parent_1[other]) | (parent_1 == parent_2[other]))
        ) | (
            (parent_2 != 0)
            & ((parent_2 == parent_1[other]) | (parent_2 == parent_2[other]))
        )
        parent_missing = (parent_1[other] == 0) | (parent_2[other] == 0)
        may_be_parent |= (
            (other >= 0)
            & (age - age[other] >= PARENT_AGE_GAP)
            & parent_missing
            & ~shares_parent
        )
        counted_as_child |= (
            (other >= 0) & (age[other] - age >= PARENT_AGE_GAP) & counts_all[other]
        )
    return may_be_parent & ~counted_as_child


class de_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Delaware TANF assistance unit member"
    documentation = (
        "False for a person who gets SSI, and for a child of 18 who doesn't meet "
        "the student rule. A person of 18 stays in as a parent, a spouse or a "
        "woman whose baby is due, and also when nobody in the family is at least "
        "12 years older. Somebody of 18 also stays in when a child at least 12 "
        "years younger could be their own. For a brother or sister of that child, "
        "enter the same parent id for both of them, or an "
        "own_children_in_household of the parent that counts both. Everybody "
        "else in the family counts as a member, even a grown child of 19 or "
        "older."
    )
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.DE
    # DSSM 3028.1 and 3028.2
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=38",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39",
    )

    # The first modeled grant is for October 2011. Before that month, everybody
    # counts as a member, so that a run for 2011 can read the earlier months.
    def formula_2011_10(person, period, parameters):
        # DSSM 3028.1: a member must be "otherwise eligible", and SSI recipients
        # aren't. Reported receipt counts too, for people whose SSI the model
        # puts at zero.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # DSSM 3028.1 includes siblings under 18. DSSM 3027.1 adds a full-time
        # student of 18 who will graduate before 19.
        limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = person("age_in_month", period)
        student = person("is_in_secondary_school", period.this_year) & person(
            "de_tanf_meets_student_rule", period
        )
        is_18 = (age >= limit.non_student) & (age < limit.student)
        # DSSM 3028.1 and 3028.2 include the child's parents, a parent's spouse
        # and a woman whose baby is due.
        parent_or_spouse = person("is_parent", period.this_year) | (
            person.marital_unit.nb_persons() == 2
        )
        p = parameters(period).gov.states.de.dhss.tanf.eligibility
        due_soon = person("is_pregnant", period.this_year) & (
            person("current_pregnancy_month", period) >= p.pregnancy_month
        )
        grown_child = is_18 & ~student & ~parent_or_spouse & ~due_soon
        # Without somebody old enough to be the parent, the 18-year-old can be
        # the other parent of a young couple, or the caretaker relative (DSSM
        # 3028.2).
        has_older_relative = person.spm_unit.max(age) - age >= PARENT_AGE_GAP
        # The 18-year-old can also be the parent of a small child. DSSM 3028.1
        # then puts them in the unit and budgets their income.
        may_be_parent = may_have_child_in_family(person, period, age)
        return ~receives_ssi & ~(grown_child & has_older_relative & ~may_be_parent)
