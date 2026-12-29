from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nc.ncdhhs.tanf.nc_tanf_excluded_non_parent_adult import (
    may_be_unnamed_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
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

    # The age limit for children starts in 1997, as the program does.
    def formula_1997(person, period, parameters):
        age_limit = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility.age_limit
        child = person("age", period) < age_limit
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        # An open parent ID can account for an own child even when the
        # adult also reports raising a grandchild.
        possible = may_be_unnamed_parent(person, period, child)
        own_child = person("own_children_in_household", period) > 0
        parent_or_spouse = person.marital_unit.any(parent | (own_child & possible))
        grandparent = person("is_grandparent_raising_grandchild", period)
        # Without the marker, the links must rule this adult out as a
        # parent of every child. A single named parent need not do so.
        marked = person.marital_unit.any(grandparent)
        identified = marked | ~possible
        return ~child & person.spm_unit.any(child) & ~parent_or_spouse & identified
