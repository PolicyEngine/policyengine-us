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
        "unspecified. Without a payer, the part-time limit applies only "
        "when at least one adult works and all working adults are part-time "
        "caretakers. If no worker is part time, full-time limits apply. "
        "Otherwise a bill without a payer counts up to the full-time limit "
        "of its own recipient. For a child claimed elsewhere, enter costs "
        "and payer hours to establish the individual limits. The SPM unit "
        "represents the assistance unit."
    )
