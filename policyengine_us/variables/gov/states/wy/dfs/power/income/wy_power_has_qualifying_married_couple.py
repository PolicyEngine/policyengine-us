from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class wy_power_has_qualifying_married_couple(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Wyoming POWER unit includes spouses with a child in common"
    definition_period = MONTH
    reference = (
        "https://rules.wyo.gov/AjaxHandler.ashx?handler=GetRuleVersionHTML&RULE_VERSION_ID=12715",
        "https://dfs.wyo.gov/accordions/snap-and-power-policy-manual-900-extended-menu/",
    )
    documentation = (
        "Both spouses and their common dependent child must be in the "
        "assistance unit. Confirm both natural or adoptive relationships "
        "on the child. At 18, full-time high school and expected graduation "
        "before 19 are required. Supply the unit flag directly if links "
        "or other necessary facts are missing."
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        marital_unit = person.marital_unit
        marriage = marital_unit.reference_entity.members_entity_id
        unit = spm_unit.members_entity_id
        age = person("monthly_age", period)
        # Ch. 1 §6(a)(iv)–(v), §9(a)(iii) and W.S. 42-2-104(b).
        student = (
            (age == 18)
            & person("wy_power_full_time_high_school", period)
            & person("wy_power_graduates_before_19", period)
        )
        dependent_child = (
            ((age < 18) | student)
            & ~person("is_parent", year)
            & ~person("wy_power_emancipated", period)
        )
        child_in_common = (
            dependent_child
            & person("wy_power_both_parents_natural_or_adoptive", period)
            & (first != second)
            & (first >= 0)
            & (second >= 0)
            & (unit[first] == unit)
            & (unit[second] == unit)
            & (marriage[first] == marriage[second])
            & (marital_unit.nb_persons()[first] == 2)
        )
        return spm_unit.any(child_in_common)
