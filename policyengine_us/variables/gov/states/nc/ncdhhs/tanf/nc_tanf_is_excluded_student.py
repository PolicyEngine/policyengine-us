from policyengine_us.model_api import *


class nc_tanf_is_excluded_student(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Older student who cannot continue in the Work First payment"
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility
        year = period.this_year
        age = person("monthly_age", period)
        birthday = person("nc_tanf_19th_birthday", year)
        month = np.datetime64(period.start.date, "M")
        birthday_known = birthday != np.datetime64("1970-01-01")
        birthday_month = birthday.astype("datetime64[M]")
        older_student_age = where(
            birthday_known,
            month >= birthday_month - MONTHS_IN_YEAR,
            (age >= p.age_limit) & (age <= p.student_age_limit),
        )
        attended = person("nc_tanf_in_high_school", year, options=[ADD]) > 0
        graduated = person("nc_tanf_graduation_date", year) != np.datetime64(
            "1970-01-01"
        )
        parent = person("is_parent", year)
        child = person("nc_tanf_is_dependent_child", period)
        return older_student_age & (attended | graduated) & ~parent & ~child
