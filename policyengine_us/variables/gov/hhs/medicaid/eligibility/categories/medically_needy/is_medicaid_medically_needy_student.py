from policyengine_us.model_api import *


class is_medicaid_medically_needy_student(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Qualifies for medically needy Medicaid as an older student"
    documentation = (
        "The state extends its medically needy child category beyond the "
        "general age limit for full-time students in secondary school or "
        "equivalent vocational or technical training."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.308",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/001/",
        "https://medicaid-documents.dhhs.utah.gov/stateplan/spa/2.2-A.pdf#page=37",
        "https://www.medicaid.gov/medicaid/spa/downloads/WV-25-0003.pdf#page=83",
    )

    def formula(person, period, parameters):
        year = period.this_year
        state = person.household("state_code_str", year)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories.child
        covered = np.isin(state, p.student_states)
        if not covered.any():
            return covered
        age = person("monthly_age", period)
        secondary = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        end = person("medicaid_medically_needy_student_program_end_date", year)
        birthday = person("medicaid_medically_needy_student_nineteenth_birthday", year)
        missing = np.datetime64("1970-01-01")
        start = np.datetime64(period.start.date)
        # A partial month counts if the student is still enrolled and
        # under 19 on its first day. An estimated completion date may
        # be missing even when the birthday is known.
        still_enrolled = (end == missing) | (end >= start)
        before_birthday = (birthday == missing) | (start < birthday)
        student = (
            covered
            & (age >= p.age_limit[state])
            & (age < p.student_age_limit)
            & secondary
            & still_enrolled
            & before_birthday
            & person("is_full_time_student", year)
            & person(
                "medicaid_medically_needy_student_expected_to_finish_before_19", year
            )
        )
        # 907 KAR 20:001 Section 1(19)(a)3-5.
        independent = person("ky_medicaid_medically_needy_student_is_independent", year)
        excluded = (state == "KY") & (independent | person("is_military", year))
        return student & ~excluded
