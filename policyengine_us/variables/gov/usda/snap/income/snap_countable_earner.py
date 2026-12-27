from policyengine_us.model_api import *


class snap_countable_earner(Variable):
    value_type = bool
    entity = Person
    label = "Countable income earner"
    documentation = (
        "Whether this person is neither a pupil whose earnings SNAP excludes nor a "
        "Federal Work-Study participant. SNAP itself excludes only a participant's "
        "work-study pay, not their other earnings (wages_outside_work_study). Energy "
        "assistance in North Carolina and Nebraska reads this variable."
    )
    definition_period = MONTH
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(3)",
    )

    def formula(person, period, parameters):
        # Children in K-12 have income excluded
        is_excluded_child = person("snap_excluded_child_earner", period)

        # Federal Work Study participants have income excluded
        is_work_study_participant = person(
            "is_federal_work_study_participant", period.this_year
        )

        return ~(is_excluded_child | is_work_study_participant)
