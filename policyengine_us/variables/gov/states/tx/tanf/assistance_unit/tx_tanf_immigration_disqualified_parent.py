from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)

# Birth statistics start at a mother's age of 10 (National Vital Statistics Reports 73-2,
# https://www.cdc.gov/nchs/data/nvsr/nvsr73/nvsr73-02.pdf).
YOUNGEST_PARENT_AGE = 10


def certifiable_child(person, period):
    """Children in the certified group, or kept out of it only because of SSI."""
    eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
    return person("tx_tanf_age_eligible_child", period) & eligible_status


def child_in_group(person, period):
    """§ 372.403(2) counts the income of the parents of "a child in the certified
    group". A child on SSI is not in it, so that child stands in only if the home has
    no other."""
    in_group = person("tx_tanf_eligible_child", period)
    return where(
        person.spm_unit.any(in_group), in_group, certifiable_child(person, period)
    )


def has_unknown_parent(person, period):
    """Whether someone may have a parent whom no id names. An id of 0 is unknown."""
    first = person("parent_1_id", period.this_year)
    second = person("parent_2_id", period.this_year)
    return (first == 0) | (second == 0) | (first == second)


def shares_named_parent(person, period, member):
    """Whether an id names the same parent for each person and for `member`, a row."""
    first = person("parent_1_id", period.this_year)
    second = person("parent_2_id", period.this_year)
    shares_parent = np.zeros(person.count, dtype=bool)
    for parent_id in (first, second):
        named = (first[member] == parent_id) | (second[member] == parent_id)
        shares_parent = shares_parent | ((member >= 0) & (parent_id != 0) & named)
    return shares_parent


def may_be_sibling(person, period, parameters):
    """Whether someone of a child's age may be a brother or sister of a child in the
    certified group, with an own return or not.

    § 372.403(3) counts the income of "each sibling of a dependent child in the
    certified group" who is disqualified. The ids rule that out only if both ids of this
    person and of every child are known, and none is shared.
    """
    p = parameters(period).gov.states.tx.tanf.age_threshold
    age = person("age_in_month", period)
    at_school = person("is_full_time_student", period)
    # Someone of 19 at school is included.
    young = (age < p.minor_child) | (at_school & (age < p.student_dependent + 1))

    child = child_in_group(person, period)
    unknown = has_unknown_parent(person, period)
    shares_parent = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        shares_parent = shares_parent | (
            child[member] & shares_named_parent(person, period, member)
        )
    open_id = unknown | person.spm_unit.any(child & unknown)
    return young & person.spm_unit.any(child) & (shares_parent | open_id)


def lives_with_named_parent(person, period):
    first, second = co_resident_parent_indices(person, period)
    return (first >= 0) | (second >= 0)


def shown_parent(person, period):
    """Whether a parent id shows someone to be the parent of a child in the group.

    A return does not show it, because the filer may be another relative. An id names
    natural, adoptive and step parents alike. No entry shows whether a parent is the
    legal parent, so a stepparent named by an id counts as a parent here.
    """
    child = child_in_group(person, period)
    return linked_child_count(person, period.this_year, child) > 0


def may_be_uncertified_young_parent(person, period):
    """Whether a dependent of a child's age whom SSI or immigration status keeps out of
    the certified group is, or may be, the parent of a child in it.

    An id shows it. Without one it stays open if the child's ids name nobody in the home
    and leave a parent out, this person is old enough, and the two share no parent.
    """
    year = period.this_year
    child = child_in_group(person, period)
    unknown = has_unknown_parent(person, period)
    open_child = child & unknown & ~lives_with_named_parent(person, year)
    age = person("age", year)
    may_be_parent = shown_parent(person, period)
    for member in group_member_indices(person.spm_unit):
        old_enough = age - age[member] >= YOUNGEST_PARENT_AGE
        may_be_parent = may_be_parent | (
            (member >= 0)
            & open_child[member]
            & old_enough
            & ~shares_named_parent(person, period, member)
        )
    dependent = person("tx_tanf_age_eligible_child", period)
    return dependent & ~person("tx_tanf_eligible_child", period) & may_be_parent


def parent_or_stepparent(person, period):
    """Whether someone is a parent, or a parent's spouse on the same return or in a
    couple's marital unit. Ids can show that the two are parent and child instead."""
    year = period.this_year
    files = person("is_tax_unit_head_or_spouse", period)
    parent = shown_parent(person, period)
    is_couple = person.marital_unit.nb_persons() == 2
    with_parent = person.tax_unit.any(parent & files) | (
        is_couple & person.marital_unit.any(parent)
    )
    first, second = co_resident_parent_indices(person, year)
    related = (
        (linked_child_count(person, year, parent) > 0)
        | ((first >= 0) & parent[first])
        | ((second >= 0) & parent[second])
    )
    return parent | (with_parent & ~related)


def unmarried_minor_parent(person, period, parameters):
    """§ 372.403(5): an "unmarried minor parent recipient"."""
    minor_age = parameters(period).gov.states.tx.tanf.age_threshold.minor_child
    in_group = person("tx_tanf_eligible_child", period) | person(
        "tx_tanf_eligible_parent", period
    )
    return (
        shown_parent(person, period)
        & in_group
        & (person("age_in_month", period) < minor_age)
        & ~person("tx_tanf_is_married", period.this_year)
    )


class tx_tanf_immigration_disqualified_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "Parent or stepparent disqualified from Texas TANF because of immigration "
        "status"
    )
    documentation = (
        "A tax filer whose status disqualifies them and whom a parent id shows to be "
        "a child's parent, or who is married to such a parent. It is also true for a "
        "filer whom an id shows to be the parent of an unmarried parent under 18 in "
        "the certified group. Without such an id the filer may be another relative, "
        "so this is false."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-201",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-409",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations",
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        year = period.this_year
        files = person("is_tax_unit_head_or_spouse", period)
        eligible_status = person("is_citizen_or_legal_immigrant", year)
        # § 372.403(5): "parents living with an unmarried minor parent recipient".
        minor_parent = unmarried_minor_parent(person, period, parameters)
        has_minor_parent = linked_child_count(person, year, minor_parent) > 0
        return (
            files
            & ~eligible_status
            & (parent_or_stepparent(person, period) | has_minor_parent)
        )
