from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.tanf.assistance_unit.tx_tanf_immigration_disqualified_parent import (
    child_in_group,
    has_unknown_parent,
    lives_with_named_parent,
    may_be_sibling,
    parent_or_stepparent,
    unmarried_minor_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class tx_tanf_immigration_disqualified_non_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = (
        "Adult with a disqualifying immigration status whom parent ids rule out as a "
        "parent for Texas TANF"
    )
    documentation = (
        "A tax filer whose status disqualifies them and who is not a parent or "
        "stepparent of any child in the certified group: the ids name two other "
        "parents for every child, or show that the filer is a grandparent. Texas does "
        "not count this person's income. The parent of an unmarried parent under 18 "
        "is different: that income counts, and this is false. Without such ids, those "
        "of a parent under 18 included, this is false too. It is also false for "
        "someone under 18, or of 18 or 19 at school, who may be a brother or sister of "
        "a child in the certified group."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        # A-1362: only a disqualified legal parent's income counts.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1360-determining-countable-income-special-household-situations",
    )
    defined_for = StateCode.TX

    def formula(person, period, parameters):
        year = period.this_year
        files = person("is_tax_unit_head_or_spouse", period)
        eligible_status = person("is_citizen_or_legal_immigrant", year)
        minor_parent = unmarried_minor_parent(person, period, parameters)
        is_parent = parent_or_stepparent(person, period) | (
            linked_child_count(person, year, minor_parent) > 0
        )

        child = child_in_group(person, period)
        unknown = child & has_unknown_parent(person, period)
        # A child whose ids name nobody in the home could be anyone's.
        unlinked = unknown & ~lives_with_named_parent(person, year)
        named = linked_child_count(person, year, unknown) > 0
        is_grandparent = linked_child_count(person, year, named) > 0
        ruled_out = ~person.spm_unit.any(unknown) | (
            is_grandparent & ~person.spm_unit.any(unlinked)
        )
        # A parent under 18 whose own ids leave a parent out may be this person's child.
        open_minor_parent = minor_parent & has_unknown_parent(person, period)
        return (
            files
            & ~eligible_status
            & ~is_parent
            & ~may_be_sibling(person, period, parameters)
            & person.spm_unit.any(child)
            & ruled_out
            & ~person.spm_unit.any(open_minor_parent)
        )
