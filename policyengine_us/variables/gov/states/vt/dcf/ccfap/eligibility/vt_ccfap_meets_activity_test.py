from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.reach_up.income.vt_reach_up_student import (
    entered,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.eligibility._caretakers import (
    caretaker_checks,
)


class vt_ccfap_meets_activity_test(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP service need test"
    reference = (
        # PDF pages 7-9
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=7",
        # PDF pages 3-4
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1110-Income-Eligibility-and-Household-Size.pdf#page=3",
    )

    def formula(spm_unit, period):
        person = spm_unit.members
        year = period.this_year
        is_adult = person("is_adult", year)
        disabled = person("is_disabled", year)
        return spm_unit.any(
            (is_adult & _has_caretaker_service_need(person, year)) | disabled
        ) | spm_unit("meets_ccdf_activity_test", year)

    def formula_2009_02_09(spm_unit, period):
        activity, _ = service_need(spm_unit, period)
        return activity


def service_need(spm_unit, period):
    """Return unit eligibility and the children blocked in a mixed unit."""
    person = spm_unit.members
    year = period.this_year
    child = person("vt_ccfap_child_before_assets", period)
    school = person("is_in_secondary_school", year) | (
        entered(person, "is_in_k12_school", year) & person("is_in_k12_school", year)
    )
    own_need = _has_caretaker_service_need(person, year)
    need = own_need | school
    adult = person("age_in_month", period) >= 18
    identified, missing = caretaker_checks(person, period, child, adult, need)
    checked = child & identified
    qualified = spm_unit.any(checked & ~missing)
    # Without evidence of responsibility, keep the existing adult test. An
    # older child in high school can't stand in for a parent who is at home.
    activity = where(spm_unit.any(checked), qualified, spm_unit.any(adult & own_need))
    health = spm_unit.any((child | ~adult) & person("is_disabled", year))
    exception = health | spm_unit("meets_ccdf_activity_test", year)
    blocked = checked & missing & spm_unit.project(qualified & ~exception)
    return activity | exception, blocked


def _has_caretaker_service_need(person, year):
    return (
        (person("employment_income", year) > 0)
        | (person("total_self_employment_income", year) > 0)
        | person("is_full_time_college_student", year)
        | person("is_disabled", year)
    )
