from policyengine_us.model_api import *


class ky_ktap_attends_school(Variable):
    value_type = bool
    entity = Person
    label = "Attends school for the Kentucky K-TAP earnings exclusion"
    definition_period = MONTH
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=8",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10142/document.engrossed.pdf#page=8",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=126",
    )
    defined_for = StateCode.KY

    def formula(person, period, parameters):
        secondary_student = person("ky_ktap_is_full_time_secondary_student", period)
        college_student = person("is_full_time_college_student", period.this_year)
        part_time = person("is_part_time_college_student", period.this_year)
        return secondary_student | college_student | part_time
