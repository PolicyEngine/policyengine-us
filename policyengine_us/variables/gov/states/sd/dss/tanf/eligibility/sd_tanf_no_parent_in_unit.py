from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
    possible_parent,
)


class sd_tanf_no_parent_in_unit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "The entries show that no parent lives in the South Dakota TANF unit"
    documentation = (
        "True when nobody in the unit is a parent of a child in it and either "
        "is_grandparent_raising_grandchild marks a member or every child names "
        "two distinct absent parents. A blank id can hide a resident parent. "
        "Enter sd_tanf_reported_real_estate_equity to specify the unit's own "
        "equity when the caretaker's relationship is uncertain."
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
        first = person("parent_1_id", period)
        second = person("parent_2_id", period)
        blank = (first == 0) | (second == 0)
        incomplete = child & (blank | (first == second))
        shown = spm_unit.any(raises_grandchild) | ~spm_unit.any(incomplete)

        # One blank id can belong to a member who has a child that no id names.
        unnamed_parent = possible_parent(person, period) & ~raises_grandchild
        uncertain = spm_unit.any(child & blank) & spm_unit.any(unnamed_parent)
        return spm_unit.any(child) & ~has_parent & shown & ~uncertain
