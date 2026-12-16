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
        "From April 2025, report who applies for or receives EAEDC. "
        "Leave membership unspecified to infer it for that person. "
        "A reported unit size alone does not identify whose income counts."
    )
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=53"
    )
