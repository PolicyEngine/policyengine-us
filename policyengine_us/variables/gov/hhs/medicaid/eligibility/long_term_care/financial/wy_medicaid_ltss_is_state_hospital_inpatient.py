from policyengine_us.model_api import *


class wy_medicaid_ltss_is_state_hospital_inpatient(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Wyoming State Hospital (IMD) inpatient flag"
    documentation = (
        "True when a Wyoming institutional applicant resides in the Wyoming "
        "State Hospital or another inpatient psychiatric Institution for "
        "Mental Diseases (IMD) under Wyoming S13 / POL M1001. Under federal "
        "IMD restrictions (42 U.S.C. § 1396d(a)(14), (16), (B)) and Wyoming "
        "S13, institutional inpatient psychiatric Medicaid coverage applies "
        "only to individuals under age 21 or aged 65 and older; applicants "
        "aged 21 through 64 fail closed as UNMODELED. Month-scoped (resets "
        "to False in unspecified months)."
    )
    reference = "https://uscode.house.gov/us/usc/t42/s1396d/"
    default_value = False

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
