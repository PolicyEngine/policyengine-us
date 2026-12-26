from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states._spouses import state_is_married
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def certifiable_child(person, period):
    """Children in the certified group, or kept out of it only because of SSI."""
    eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
    return person("tx_tanf_age_eligible_child", period) & eligible_status


def has_unknown_parent(person, period):
    """Whether someone may have a parent whom no id names. An id of 0 is unknown."""
    first = person("parent_1_id", period.this_year)
    second = person("parent_2_id", period.this_year)
    return (first == 0) | (second == 0) | (first == second)


def lives_with_named_parent(person, period):
    first, second = co_resident_parent_indices(person, period)
    return (first >= 0) | (second >= 0)


def spouse_files_elsewhere(person, period):
    """Whether someone lives with a spouse who is on another tax return."""
    spouse = _ssi_spouse_index(person, period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    return (spouse >= 0) & (tax_unit[spouse] != tax_unit)


def lives_with_another_adult(person, period):
    """Whether an adult in the home neither files on the person's return nor is
    married to someone who does."""
    files = person("is_tax_unit_head_or_spouse", period)
    adult = files | ~person("tx_tanf_age_eligible_child", period)
    spouse_elsewhere = files & spouse_files_elsewhere(person, period.this_year)
    filers_and_spouses = person.tax_unit.sum(files) + person.tax_unit.sum(
        spouse_elsewhere
    )
    return person.spm_unit.sum(adult) > filers_and_spouses


def lives_with_another_family(person, period):
    """Whether the home has a child of another family on another return.

    A spouse, or a parent and child, on two returns tie these returns together. A child
    on a return without such a tie is in another family.
    """
    year = period.this_year
    files = person("is_tax_unit_head_or_spouse", period)
    child = certifiable_child(person, period)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    first, second = co_resident_parent_indices(person, year)
    parent_elsewhere = child & (
        ((first >= 0) & (tax_unit[first] != tax_unit))
        | ((second >= 0) & (tax_unit[second] != tax_unit))
    )
    tied = person.tax_unit.any(
        parent_elsewhere
        | (linked_child_count(person, year, parent_elsewhere) > 0)
        | (files & spouse_files_elsewhere(person, year))
    )
    elsewhere = person.spm_unit.sum(child) > person.tax_unit.sum(child)
    return where(tied, person.spm_unit.any(child & ~tied), elsewhere)


def shown_parent(person, period):
    """Whether a parent id or a child's return shows someone to be a parent.

    The return shows it only if no id names a parent in the home and no other adult
    lives there. Otherwise the filer may be a grandparent of the child, and the other
    adult the parent.
    """
    year = period.this_year
    child = certifiable_child(person, period)
    presumed = (
        person("is_tax_unit_head_or_spouse", period)
        & person.tax_unit.any(
            child
            & has_unknown_parent(person, period)
            & ~lives_with_named_parent(person, year)
        )
        & ~lives_with_another_adult(person, period)
    )
    return (linked_child_count(person, year, child) > 0) | presumed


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
        & ~state_is_married(person, period.this_year)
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
        "A tax filer whose status disqualifies them and whom parent ids show to be "
        "a child's parent, or who is married to a parent. If the ids name no parent "
        "in the home, the filers on the child's return count as the parents, unless "
        "another adult lives there. Then the filer may be a parent or another "
        "relative, so this is false. It is also false if the home has a second "
        "family with a child, because the model has one certified group per home. In "
        "a home without one, it is true for a filer whom an id shows to be the parent "
        "of an unmarried parent under 18 in the certified group."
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
        is_parent = parent_or_stepparent(person, period) & ~lives_with_another_family(
            person, period
        )

        # § 372.403(5): "parents living with an unmarried minor parent recipient",
        # unless the home has a child on a third return.
        minor_parent = unmarried_minor_parent(person, period, parameters)
        others = certifiable_child(person, period) & ~person.tax_unit.any(minor_parent)
        second_family = person.spm_unit.sum(others) > person.tax_unit.sum(others)
        has_minor_parent = linked_child_count(person, year, minor_parent) > 0
        return (
            files & ~eligible_status & (is_parent | (has_minor_parent & ~second_family))
        )
