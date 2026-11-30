from policyengine_us.model_api import *


class ma_eaedc_care_recipient(Variable):
    value_type = bool
    entity = Person
    label = "Recipient of qualifying care for Massachusetts EAEDC"
    documentation = (
        "Set on a disabled person in the same SPM unit and home as the sole "
        "caregiver applicant. The applicant must be required to provide "
        "constant care in the home, and the person would need institutional "
        "care without it. Set only when those facts have been verified."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=59"
