from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


class sd_tanf_no_parent_in_unit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The entries show that no parent lives in the South Dakota TANF unit"
    documentation = (
        "True when nobody in the unit is a parent of a child in it and either "
        "is_grandparent_raising_grandchild marks a member or every child has a "
        "parent id. Without such an entry it is false, because a parent and a "
        "relative who raises the child then look the same."
    )
    definition_period = YEAR
    defined_for = StateCode.SD
    # ARSD 67:10:01:05(5)
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html"

    def formula_1997_09_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.tanf.eligibility.age_limit
        person = spm_unit.members
        child = person("age", period) < p.non_student
        has_parent = spm_unit.any(is_parent_of_child_in_spm_unit(person, period, child))

        raises_grandchild = person("is_grandparent_raising_grandchild", period)
        without_ids = child & ~has_parent_ids(person, period)
        shown = spm_unit.any(raises_grandchild) | ~spm_unit.any(without_ids)

        # One blank id can belong to a member who has a child that no id names.
        one_id = child & (
            (person("parent_1_id", period) == 0) | (person("parent_2_id", period) == 0)
        )
        unnamed_parent = possible_parent(person, period) & ~raises_grandchild
        uncertain = spm_unit.any(one_id) & spm_unit.any(unnamed_parent)
        return spm_unit.any(child) & ~has_parent & shown & ~uncertain
