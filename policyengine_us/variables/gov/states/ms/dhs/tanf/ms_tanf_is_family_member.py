from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
    unlinked_parent,
)


class ms_tanf_is_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Mississippi TANF family member"
    documentation = (
        "Whether the person belongs to the TANF family, before SSI and "
        "immigration status leave anyone out: the children under 18, their legal "
        "parents and, with no parent in the home, a caretaker relative. A "
        "parent whom parent_1_id or parent_2_id names belongs, related to the "
        "head or not, so name both parents if both live in the home. An adult "
        "who is neither a parent nor a parent's spouse doesn't belong if every "
        "child's ids name a parent in the home, or if the adult is somebody's "
        "tax dependent. An adult with own_children_in_household whom no child's "
        "ids name still belongs. Without these entries every relative of the "
        "head or spouse belongs."
    )
    definition_period = MONTH
    defined_for = StateCode.MS
    # PDF pages 152, 192-193, 263
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=192"

    def formula(person, period, parameters):
        year = period.this_year
        related = person("is_related_to_head_or_spouse", year)
        child = related & person("ms_tanf_meets_child_age_limit", period)
        parent = linked_child_count(person, year, child) > 0
        spouse = person("ssi_co_resident_spouse_index", year)
        parents_spouse = (spouse >= 0) & parent[spouse]
        # A pregnant adult can qualify the family, so she stays in.
        may_belong = (
            child
            | parent
            | parents_spouse
            | unlinked_parent(person, year)
            | person("is_pregnant", year)
        )
        first, second = co_resident_parent_indices(person, year)
        parents_known = ~person.spm_unit.any(child & (first < 0) & (second < 0))
        other_adult = (
            person.spm_unit.any(child)
            & ~may_belong
            & (parents_known | person("is_tax_unit_dependent", year))
        )
        return parent | (related & ~other_adult)
