from policyengine_us.model_api import *


class ma_eaedc_caregiver_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Applicant under the Massachusetts EAEDC caring-for-the-disabled rule"
    documentation = (
        "Set on the sole applicant in the SPM unit for a month when assessing "
        "EAEDC under the caring-for-the-disabled rule. Identify the person "
        "receiving care using ma_eaedc_care_recipient."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=59"
