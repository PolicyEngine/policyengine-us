from policyengine_us.model_api import *


class va_tanf_is_qualifying_student(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF student earnings disregard school requirements"
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/vacode/title63.2/chapter6/section63.2-602/",
        # TANF Manual 305.1, PDF pages 31-33
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=31",
    )
    documentation = (
        "Supply monthly status when school enrollment or attendance is known. "
        "The student must attend secondary school or equivalent training, "
        "meet local school board requirements, and attend full-time at age 18. "
        "Otherwise, use annual enrollment and full-time status as proxies."
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("monthly_age", period)
        secondary = person("is_in_secondary_school", year)
        full_time = person("is_full_time_student", year)
        return secondary & ((age < 18) | full_time)
