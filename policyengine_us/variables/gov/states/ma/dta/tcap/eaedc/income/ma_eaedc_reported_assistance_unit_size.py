from policyengine_us.model_api import *


class ma_eaedc_reported_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Reported Massachusetts EAEDC assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The number of people in the EAEDC assistance unit, when known. "
        "It sets the standard of assistance for one unit of that size. "
        "Zero indicates that the size has not been reported."
    )
    reference = (
        # PDF pages 53, 58
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=53",
    )
