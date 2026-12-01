from policyengine_us.model_api import *


class nc_tanf_is_student_of_continuation_age(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Student within North Carolina Work First continuation limits"
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1"
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        # The new threshold applies in the month the August 2009 law took effect.
        p = parameters(period.stop).gov.states.nc.ncdhhs.tanf.eligibility
        month = np.datetime64(period.start.date, "M")
        birthday = person("nc_tanf_19th_birthday", period.this_year)
        birthday_known = birthday != np.datetime64("1970-01-01")
        birthday_month = birthday.astype("datetime64[M]")
        age = person("monthly_age", period)
        last_age = person("monthly_age", period.offset(-1))
        reaches_age_limit = (age == p.student_age_limit) & (last_age < age)
        age_eligible = where(
            birthday_known,
            month <= birthday_month,
            (age < p.student_age_limit) | reaches_age_limit,
        )

        expected = person("nc_tanf_expected_graduation_date", period)
        graduated = person("nc_tanf_graduation_date", period.this_year)
        graduation_known = graduated != np.datetime64("1970-01-01")
        expected_known = expected != np.datetime64("1970-01-01")
        # An actual graduation date supplies the deadline when no expectation
        # was reported. The statutory test compares calendar days.
        deadline = where(expected_known, expected, graduated)
        timely = (~birthday_known | ~(expected_known | graduation_known)) | (
            deadline <= birthday
        )
        graduation_month = graduated.astype("datetime64[M]")
        before_cutoff = ~graduation_known | (month <= graduation_month)
        in_school = person("nc_tanf_in_high_school", period) | (
            graduation_known & (month == graduation_month)
        )
        return (
            (p.student_age_limit > p.age_limit)
            & age_eligible
            & timely
            & before_cutoff
            & in_school
        )
