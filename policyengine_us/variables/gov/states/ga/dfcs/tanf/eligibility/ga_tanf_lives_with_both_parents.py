from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.eligibility._deprivation import (
    child_parents,
)


class ga_tanf_lives_with_both_parents(Variable):
    value_type = bool
    entity = Person
    label = "Lives with both parents under the Georgia TANF deprivation rules"
    documentation = (
        "Whether both of a child's natural or adoptive parents live in the "
        "child's SPM unit. Sections 1315 and 1319 base deprivation on the "
        "child's own parents, and Section 1622 treats a stepparent "
        "separately. The shared parent ids and own_children_in_household "
        "include stepparents and do not record parent type, so the default "
        "counts a stepparent they name as a second parent. When they name a "
        "stepparent, set this to false for that child. Setting it for one "
        "person for a year sets it to false for everyone else not given a "
        "value for that year, so also set it to true for each child who "
        "lives with two natural or adoptive parents."
    )
    definition_period = YEAR
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1315/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1319/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1622/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        count = np.zeros(person.count, dtype=int)
        for _, is_parent in child_parents(person, period):
            count = count + is_parent
        return count >= 2
