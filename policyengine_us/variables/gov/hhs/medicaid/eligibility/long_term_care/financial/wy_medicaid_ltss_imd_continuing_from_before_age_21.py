from policyengine_us.model_api import *


class wy_medicaid_ltss_imd_continuing_from_before_age_21(Variable):
    value_type = bool
    entity = Person
    label = (
        "Wyoming State Hospital (IMD) age-21 inpatient psychiatric "
        "continuation from before age 21"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a 21-year-old Wyoming institutional applicant began "
        "covered inpatient psychiatric services in the Wyoming State "
        "Hospital or another Institution for Mental Diseases (IMD) "
        "immediately before turning age 21 and continues to require those "
        "services, extending Medicaid IMD coverage until age 22 (or "
        "discharge) under 42 U.S.C. § 1396d(h)(1)(C) and Wyoming State "
        "Plan Attachment 3.1-A Item 16. Month-scoped (resets to False in "
        "unspecified months)."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396d/",
        "https://health.wyo.gov/wp-content/uploads/2024/08/40-9015_ATT_3.1_a-1-8.9.24.pdf#page=43",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
