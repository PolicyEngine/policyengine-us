from policyengine_us.model_api import *


class va_tanf_is_qualifying_student(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF student earnings disregard school requirements"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        # 22VAC40-295-50(D)
        "https://law.lis.virginia.gov/admincode/title22/agency40/chapter295/section50/",
        # TANF Manual 305.1, PDF pages 31-33
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=31",
    )
    documentation = (
        "Supply monthly status when school enrollment or attendance is known. "
        "Otherwise, attendance counts, part-time or full-time. The "
        "model takes ages 5 to 17 as in school unless is_in_k12_school says "
        "otherwise."
    )

    def formula(person, period, parameters):
        year = period.this_year
        secondary = person("is_in_secondary_school", year)
        full_time = person("is_full_time_student", year)
        part_time_college = person("is_part_time_college_student", year)
        k12 = person("is_in_k12_school", year)
        return secondary | full_time | part_time_college | k12
