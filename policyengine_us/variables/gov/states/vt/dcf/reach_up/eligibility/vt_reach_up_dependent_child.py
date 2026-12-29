from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.eligibility.vt_reach_up_lives_with_caretaker import (
    vt_reach_up_lives_with_caretaker,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.eligibility.vt_reach_up_full_time_secondary_student import (
    vt_reach_up_full_time_secondary_student,
)
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    resolved,
)


class vt_reach_up_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Vermont Reach Up dependent child"
    definition_period = MONTH
    reference = "https://legislature.vermont.gov/statutes/section/33/011/01101"
    defined_for = StateCode.VT

    def formula(person, period, parameters):
        limits = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        return _qualifies(person, period, limits.non_student, limits.student)

    def formula_2024_01_01(person, period, parameters):
        gov = parameters(period).gov
        limit = (
            gov.states.vt.dcf.reach_up.eligibility.full_time_secondary_student_age_limit
        )
        return _qualifies(
            person, period, gov.hhs.tanf.cash.eligibility.age_limit.non_student, limit
        )


def _qualifies(person, period, child_limit, student_limit):
    # Compare whole years: 17.95 in May and 18.03 in June make June the birthday month.
    age = np.floor(person("age_in_month", period))
    previous_age = np.floor(person("age_in_month", period.offset(-1)))
    # Rule 2221(b)-(c) includes the month the child reaches the limit.
    # An unchanged integer age alone does not identify a birthday month.
    minor = (age < child_limit) | ((age == child_limit) & (previous_age < child_limit))
    on_time = person("vt_reach_up_expected_to_finish_on_time", period)
    delayed = person("vt_reach_up_disability_delays_completion", period)
    birthday = (age == student_limit) & (previous_age < student_limit)
    student = resolved(
        person,
        period,
        "vt_reach_up_full_time_secondary_student",
        vt_reach_up_full_time_secondary_student.formula,
    )
    qualifies = ((age < student_limit) & (on_time | delayed)) | (birthday & delayed)
    return resolved(
        person,
        period,
        "vt_reach_up_lives_with_caretaker",
        vt_reach_up_lives_with_caretaker.formula,
    ) & (minor | (student & qualifies))
