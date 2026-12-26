from policyengine_us.model_api import *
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
        "in the home, the filers on the child's return count as the parents. A "
        "single filer on another return whom no id names may be a parent or another "
        "relative, so this is false."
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
        child = certifiable_child(person, period)
        # The filers on a child's return, if no id names a parent in the home.
        presumed = files & person.tax_unit.any(
            child
            & has_unknown_parent(person, period)
            & ~lives_with_named_parent(person, year)
        )
        parent = (linked_child_count(person, year, child) > 0) | presumed

        # A parent's spouse, on the same return or in a couple's marital unit,
        # unless ids show that the two are parent and child.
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
        is_parent = parent | (with_parent & ~related)
        return files & ~eligible_status & is_parent
