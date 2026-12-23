from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_any,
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
        "or a parent who receives SSI. Grandparents, stepparents and unrelated "
        "partners are outside. The resource test reads this to decide whether a "
        "household's property can count without a report. Family size and income "
        "still use the whole SPM unit. If the SPM unit supplies parent_1_id, "
        "parent_2_id or own_children_in_household, those inputs identify the "
        "parents, and a stepparent they name is treated as a parent. Otherwise "
        "the head and spouse of the child's tax unit are taken for the parents, "
        "unless is_grandparent_raising_grandchild is true or they are more than "
        "50 years older than the child."
    )
    # PDF pages 112, 163, 402-403, 421
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=112"

    def formula(person, period, parameters):
        year = period.this_year
        child = person("is_person_demographic_tanf_eligible", period)
        known_parent = is_parent_of_any(person, year, child)
        has_relationships = person.spm_unit.any(
            person("is_parent", year) | has_parent_ids(person, year)
        )
        # Without relationship inputs, presume that the head and spouse are the
        # parents. The age gap imputes a relationship, as in
        # mo_tanf_is_parent_of_dependent_child. It isn't law.
        age = person("age", year)
        oldest_child = person.tax_unit.max(where(child, age, -np.inf))
        presumed_parent = (
            person("is_tax_unit_head_or_spouse", year)
            & person.tax_unit.any(child)
            & (age - oldest_child <= 50)
            & ~person("is_grandparent_raising_grandchild", year)
        )
        parent = where(has_relationships, known_parent, presumed_parent)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        has_child = person.spm_unit.any(child)
        return has_child & ~child & (receives_ssi | ~parent)
