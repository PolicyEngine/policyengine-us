from policyengine_us.model_api import MONTHS_IN_YEAR, where


def age_in_month(person, period):
    age = person("monthly_age", period)
    annual_age = person("age", period.this_year)
    # Core pads missing rows with zero. The model marks explicit ages per
    # person, so a newborn's reported zero wins over the default annual age.
    reported = person("medicaid_ltss_monthly_age_explicit_marker", period)
    return where((age == 0) & ~reported, annual_age, age)


def is_dependent_child(person, period, age_limit):
    year = period.this_year
    age = age_in_month(person, period)
    reported = person("medicaid_ltss_monthly_age_explicit_marker", period)
    precise_age = reported | (age != person("age", year))
    turns_18 = (
        precise_age
        & (age >= age_limit.non_student)
        & (age < age_limit.non_student + 1 / MONTHS_IN_YEAR)
    )
    exit_month = person("ri_works_secondary_school_exit_month", year)
    month = period.start.month
    enrolled_full_time = person("is_in_secondary_school", year) & person(
        "is_full_time_student", year
    )
    before_exit = (exit_month == 0) | (month < exit_month)
    full_time_secondary = (enrolled_full_time & before_exit) | (month == exit_month)
    completion_eligible = (not age_limit.completion_required) | person(
        "ri_works_expects_to_finish_secondary_school_before_19", period
    )
    student = (age < age_limit.student) & full_time_secondary & completion_eligible
    young_child = (age < age_limit.non_student) | turns_18
    return young_child | student


def is_dependent_child_in_case(person, period, age_limit):
    child = is_dependent_child(person, period, age_limit)
    is_parent = person("is_parent", period.this_year) | person(
        "is_pregnant", period.this_year
    )
    # In a unit with only children, a parent or pregnant minor can head a case.
    inferred_head = is_parent & ~person.spm_unit.any(~child)
    case_head = person("ri_works_is_case_head", period) | inferred_head
    return child & ~case_head
