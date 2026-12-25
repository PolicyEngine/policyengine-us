from policyengine_us.model_api import *


class wy_power_full_time_high_school(Variable):
    value_type = bool
    entity = Person
    label = "Attends high school full time for Wyoming POWER"
    definition_period = MONTH
    reference = "https://rules.wyo.gov/AjaxHandler.ashx?handler=GetRuleVersionHTML&RULE_VERSION_ID=12715"
    documentation = (
        "Under Ch. 1 §§6 and 9, attendance must be full time at high "
        "school. Infer this from secondary enrollment and full-time status "
        "only when college is not the source of that status. Supply actual "
        "attendance for dual "
        "enrollment."
    )
    defined_for = StateCode.WY

    def formula(person, period, parameters):
        year = period.this_year
        return (
            person("is_in_secondary_school", year)
            & person("is_full_time_student", year)
            & ~person("is_full_time_college_student", year)
        )
