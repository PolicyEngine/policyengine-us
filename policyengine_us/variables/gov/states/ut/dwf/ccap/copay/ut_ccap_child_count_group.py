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
        "https://jobs.utah.gov/Infosource/eligibilitymanual/Obsolete_Policy/Obsolete_Tables,_Appendices,_and_Charts/Table_4/Obsolete_Table_4_(10_01_23_to_09_30_24).htm",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        eligible = person("ut_ccap_eligible_child", period)
        weekly_hours = person("ut_ccap_weekly_care_hours", period)
        eligible_in_care = eligible & (weekly_hours != 0)
        return _child_count_group(spm_unit.sum(eligible_in_care))


def _child_count_group(count):
    return select(
        [count <= 1, count == 2],
        [UTCCAPChildCountGroup.ONE, UTCCAPChildCountGroup.TWO],
        default=UTCCAPChildCountGroup.THREE_PLUS,
    )
