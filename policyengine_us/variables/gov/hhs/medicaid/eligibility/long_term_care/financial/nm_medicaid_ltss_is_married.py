from policyengine_us.model_api import *


class nm_medicaid_ltss_is_married(Variable):
    value_type = bool
    entity = Person
    label = "New Mexico Medicaid LTSS applicant is currently married (person-level override)"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a New Mexico institutional Medicaid applicant or recipient "
        "is currently married even if modeled in a singleton marital_unit "
        "(for example, when spouses reside in different facilities and share "
        "a multi-person Family with relatives). Used for the pre-MCCA strict "
        "< $2,000 individual resource limit under 8.281.500.15(A) NMAC without "
        "inferring marriage from another couple in the same Family."
    )
    reference = "https://srca.nm.gov/parts/title08/08.281.0500.html"
