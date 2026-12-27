from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._spouses import state_is_married
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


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


def lives_with_named_parent(person, period):
    first, second = co_resident_parent_indices(person, period)
    return (first >= 0) | (second >= 0)


def shown_parent(person, period):
    """Whether a parent id shows someone to be the parent of a child in the group.

    A return does not show it, because the filer may be another relative.
    """
    child = child_in_group(person, period)
    return linked_child_count(person, period.this_year, child) > 0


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
