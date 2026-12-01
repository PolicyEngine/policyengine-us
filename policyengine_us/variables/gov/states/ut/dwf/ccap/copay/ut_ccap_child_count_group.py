from policyengine_us.model_api import *


class UTCCAPChildCountGroup(Enum):
    ONE = "One child"
    TWO = "Two children"
    THREE_PLUS = "More than two children"


class ut_ccap_child_count_group(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = UTCCAPChildCountGroup
    default_value = UTCCAPChildCountGroup.ONE
    definition_period = MONTH
    label = "Utah CCAP children receiving subsidy group"
    defined_for = StateCode.UT
    reference = (
        "https://jobs.utah.gov/occ/provider/table1026.pdf#page=1",
        # PDF pages 42-45
        "https://jobs.utah.gov/occ/ccdfplan.pdf#page=42",
    )

    def formula(spm_unit, period, parameters):
        eligible_children = add(spm_unit, period, ["ut_ccap_eligible_child"])
        return _child_count_group(eligible_children)

    def formula_2024_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        eligible = person("ut_ccap_eligible_child", period)
        has_hours = person("is_child", year) & (
            person("childcare_hours_per_week", year) > 0
        )
        unit_has_hours = spm_unit.project(spm_unit.any(has_hours))
        # Use eligible children when the unit has no reported care hours.
        eligible_in_care = eligible & (~unit_has_hours | has_hours)
        return _child_count_group(spm_unit.sum(eligible_in_care))


def _child_count_group(count):
    return select(
        [count <= 1, count == 2],
        [UTCCAPChildCountGroup.ONE, UTCCAPChildCountGroup.TWO],
        default=UTCCAPChildCountGroup.THREE_PLUS,
    )
