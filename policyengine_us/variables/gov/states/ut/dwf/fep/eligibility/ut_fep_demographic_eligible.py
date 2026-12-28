from policyengine_us.model_api import *


class ut_fep_demographic_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah FEP due to a minor child or qualifying pregnancy"
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac04_04.pdf#page=142",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep.eligibility
        person = spm_unit.members
        year = period.this_year
        age = person("age", year)
        secondary = person("is_in_secondary_school", year)
        full_time = person("is_full_time_student", year)
        completion = person("ut_fep_school_completion_verified", period)
        answer = completion.possible_values
        # is_full_time_student is false at 18 unless somebody enters it, so it can't
        # tell a part-time student from a blank entry. Without the school's answer,
        # secondary school alone decides.
        qualifies = (completion == answer.NOT_STATED) | (
            full_time & (completion == answer.VERIFIED)
        )
        older_child = (age < p.student_age_limit) & secondary & qualifies
        child = (age < p.child_age_limit) | older_child

        due_date = person("ut_fep_verified_due_date", period)
        due_month = due_date.astype("datetime64[M]")
        month = np.datetime64(period.start.date, "M")
        verified = due_date != np.datetime64(date.min)
        pregnancy = verified & (month >= due_month - p.months_before_due_month)
        return spm_unit.any(child | pregnancy)
