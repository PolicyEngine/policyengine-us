from policyengine_us.model_api import *


class MassachusettsEAEDCMembership(Enum):
    UNSPECIFIED = "Infer membership"
    INCLUDED = "Included in the assistance unit"
    EXCLUDED = "Excluded from the assistance unit"


class ma_eaedc_reported_assistance_unit_membership(Variable):
    value_type = Enum
    entity = Person
    possible_values = MassachusettsEAEDCMembership
    default_value = MassachusettsEAEDCMembership.UNSPECIFIED
    definition_period = MONTH
    defined_for = StateCode.MA
    label = "Reported membership in the Massachusetts EAEDC assistance unit"
    documentation = (
        "Report who applies for or receives EAEDC. "
        "Leave membership unspecified to infer it for that person. "
        "Two or more people reported as included share one unit. "
        "A reported unit size alone does not identify whose income counts. "
        'Under 106 CMR 704.310(A)(5) the caretaker "may include or exclude '
        'himself or herself only", so a guardian is counted unless reported '
        "as excluded. Report a dependent child, or the child's sibling, as "
        "excluded only when they get TAFDC or SSI or lack an eligible "
        "immigration status (106 CMR 703.700(C) and (F))."
    )
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=53",
        # PDF pages 115-116
        "https://www.mass.gov/doc/chapter-703-nonfinancial-eligibility-0/download#page=115",
    )
