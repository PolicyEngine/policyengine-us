from policyengine_us.model_api import *


class medicaid_ltss_prior_month_student_exclusion_eligible_explicit_marker(Variable):
    value_type = bool
    entity = Person
    label = "Explicit monthly input marker for medicaid_ltss_prior_month_student_exclusion_eligible"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Internal per-person marker set by LTSS input preprocessing when a "
        "person explicitly supplies medicaid_ltss_prior_month_student_exclusion_eligible "
        "for a given month, so one applicant's explicit False does not suppress "
        "another applicant's prior-month student exclusion history."
    )

    def formula(person, period, parameters):
        return False
