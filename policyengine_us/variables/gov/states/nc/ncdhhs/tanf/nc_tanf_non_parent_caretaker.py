from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class nc_tanf_non_parent_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Identified North Carolina Work First non-parent caretaker or spouse"
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2"
    )

    def formula(person, period, parameters):
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        child = person("age", period) < age_limit
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        parent_or_spouse = person.marital_unit.any(parent)
        grandparent = person("is_grandparent_raising_grandchild", period)
        # Without a grandparent marker, any child with missing links could
        # belong to this adult. A false is_parent alone tells us nothing.
        all_children_linked = person.spm_unit.any(child) & ~person.spm_unit.any(
            child & ~has_parent_ids(person, period)
        )
        identified = person.marital_unit.any(grandparent) | all_children_linked
        return ~child & ~parent_or_spouse & identified
