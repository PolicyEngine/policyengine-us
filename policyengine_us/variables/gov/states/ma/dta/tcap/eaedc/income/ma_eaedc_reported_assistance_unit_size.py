from policyengine_us.model_api import *


class ma_eaedc_reported_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Reported Massachusetts EAEDC assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The number of people in the EAEDC assistance unit, when known. "
        "Zero indicates that the size has not been reported."
    )
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=53",
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=58",
    )
