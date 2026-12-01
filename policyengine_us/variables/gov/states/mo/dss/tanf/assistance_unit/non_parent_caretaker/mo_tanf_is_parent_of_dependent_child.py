from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


def has_linked_dependent_child_in_spm_unit(person, period, dependent_child):
    spm_unit = person.spm_unit.reference_entity.members_entity_id
    linked_parent = np.zeros(person.count, dtype=bool)
    for parent in co_resident_parent_indices(person, period):
        relevant = dependent_child & (parent >= 0) & (spm_unit[parent] == spm_unit)
        linked_parent |= np.bincount(parent[relevant], minlength=person.count) > 0
    return linked_parent


class mo_tanf_is_parent_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Missouri TANF parent of a dependent child"
    documentation = (
        "Whether this person is the biological or adoptive parent of a "
        "dependent child in January. A child's parent_1_id or parent_2_id "
        "identifies a parent who lives in the same household and SPM unit, "
        "including a parent in a separate tax unit. When both parent ids "
        "are unknown, the model infers parenthood within the child's tax "
        "unit from is_parent and a 12- to 50-year age gap. A known link "
        "to another person or to an absent parent rules out that child's "
        "age-gap fallback. The own-child count used by is_parent can "
        "include adults and children outside the tax unit. Membership "
        "across tax units requires a child's link even when this flag is "
        "supplied as an input. Shared parent ids also identify stepparents. "
        "To correct a known link that names a stepparent, set this flag "
        "true for every applicable biological or adoptive parent in that "
        "year and false for stepparents. A flag input sets unspecified "
        "people to false for that year. Unknown links still allow the "
        "head or spouse proxy within the child's tax unit for adults "
        "who are not marked as non-parent caretakers. Stepparent income "
        "deeming under 13 CSR 40-2.310(8)(B)1.D.(II) requires separate "
        "modeling."
    )
    definition_period = YEAR
    reference = (
        "https://my.mo.gov/cms_fsd?id=kb_article_view&sys_kb_id=98e1ef0c1b543650ba12657ae54bcbd1",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-05/",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://www.sos.mo.gov/cmsimages/adrules/csr/current/13csr/13c40-2.pdf#page=30",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # The flag is annual and reads January's dependent children, so a
        # change in who is a dependent child later in the year (for example
        # a child aging out through monthly_age inputs) does not update it.
        dependent_child = person("mo_tanf_dependent_child", period.first_month)
        linked_parent = has_linked_dependent_child_in_spm_unit(
            person, period, dependent_child
        )

        # Only fully unknown child links permit the unchanged 12–50 fallback.
        # Known but absent parents are still known and do not permit it.
        # Dependent children's ages span less than the 38-year window, so
        # the youngest/oldest shortcut is equivalent to checking each child.
        unknown_child = dependent_child & ~has_parent_ids(person, period)
        has_own_children = person("is_parent", period)
        age = person("age", period)
        youngest = person.tax_unit.min(where(unknown_child, age, np.inf))
        oldest = person.tax_unit.max(where(unknown_child, age, -np.inf))
        fallback = has_own_children & (age - youngest >= 12) & (age - oldest <= 50)
        return linked_parent | fallback
