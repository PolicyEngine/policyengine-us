from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class sd_tanf_no_parent_in_unit(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota TANF unit with evidence of no resident parent"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        child = person("age", period) < 18
        parent = is_parent_of_child_in_spm_unit(person, period, child)
        grandparent = person("is_grandparent_raising_grandchild", period)
        all_linked = spm_unit.any(child) & ~spm_unit.any(
            child & ~has_parent_ids(person, period)
        )
        return ~spm_unit.any(parent) & (spm_unit.any(grandparent) | all_linked)
