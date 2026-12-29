from policyengine_us.model_api import *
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
        person = spm_unit.members
        year = period.this_year
        # Check service need independently of assets and payment.
        child = person("vt_ccfap_child_before_assets", period)
        need = _has_caretaker_service_need(person, year)
        # Apply the is_adult cutoff in the service month.
        adult = person("age_in_month", period) >= 18
        identified, missing_need = caretaker_checks(person, year, child, adult, need)
        # Without evidence of responsibility, keep the existing adult test.
        checked = child & identified
        activity = where(
            spm_unit.any(checked),
            ~spm_unit.any(checked & missing_need),
            spm_unit.any(adult & need),
        )
        health = spm_unit.any((child | ~adult) & person("is_disabled", year))
        # The family may have another approved activity such as job search.
        return activity | health | spm_unit("meets_ccdf_activity_test", year)


def _has_caretaker_service_need(person, year):
    return (
        (person("employment_income", year) > 0)
        | (person("total_self_employment_income", year) > 0)
        | person("is_full_time_college_student", year)
        | person("is_disabled", year)
    )
