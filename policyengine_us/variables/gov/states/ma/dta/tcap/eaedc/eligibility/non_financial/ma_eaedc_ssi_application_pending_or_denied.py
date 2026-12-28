from policyengine_us.model_api import *


class ma_eaedc_ssi_application_pending_or_denied(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts EAEDC applicant awaiting SSI or denied SSI"
    default_value = True
    documentation = (
        "Set for a month when this EAEDC applicant has a verified pending SSI "
        "application or a verified SSI denial. Set to false for a month with "
        "neither. If omitted, the elderly test uses modeled SSI eligibility."
    )
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-703-transitional-cash-assistance-program-nonfinancial-eligibility/download#page=58"
