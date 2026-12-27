from policyengine_us.model_api import *


class ri_medicaid_ltss_has_medicare_eligibility_or_enrollment(Variable):
    value_type = bool
    entity = Person
    label = "Rhode Island Medicaid LTSS applicant (ages 19-64) is Medicare eligible or enrolled"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Month-scoped indicator that a Rhode Island adult Medicaid LTSS "
        "applicant aged 19 through 64 is eligible for or enrolled in Medicare, "
        "as required for the 300% SSI Special Income institutional pathway "
        "under 210-RICR-50-00-6 § 6.4(C)(2)(b) (alongside SSI eligibility "
        "under § 6.4(C)(2)(a) or PolicyEngine's annual is_medicare_eligible / "
        "medicare_enrolled indicators). A monthly formula resets this input "
        "to False in unspecified months."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-6"

    def formula(person, period, parameters):
        return False
