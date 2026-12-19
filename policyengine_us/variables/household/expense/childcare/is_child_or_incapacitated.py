from policyengine_us.model_api import *


class is_child_or_incapacitated(Variable):
    value_type = bool
    entity = Person
    label = "Is under 18 or cannot care for themselves"
    definition_period = YEAR
    documentation = (
        "Whether a dependent care deduction that covers a child or an "
        "incapacitated person covers this person. Any of three inputs marks "
        "someone as unable to care for themselves, because state child care "
        "programs read different ones: is_disabled, is_incapable_of_self_care "
        "or has_developmental_delay. Court supervision alone does not."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(d)(4)",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(1)(ii)",
    )

    def formula(person, period, parameters):
        return (
            person("is_child", period)
            | person("is_disabled", period)
            | person("is_incapable_of_self_care", period)
            | person("has_developmental_delay", period)
        )
