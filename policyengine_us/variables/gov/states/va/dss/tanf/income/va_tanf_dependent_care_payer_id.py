from policyengine_us.model_api import *


class va_tanf_dependent_care_payer_id(Variable):
    value_type = int
    entity = Person
    label = "Virginia TANF dependent care payer ID"
    definition_period = MONTH
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=53"
    documentation = (
        "On the care recipient, enter the nonzero person_id of the employed "
        "assistance-unit member paying for their care. Zero leaves the payer "
        "unspecified. The SPM unit represents the assistance unit."
    )
