from policyengine_us.model_api import *


class ne_aabd_spouse_countable_va(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD countable VA benefits of an ineligible spouse"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    documentation = (
        "Enter on the ineligible spouse the monthly portion of veterans_benefits "
        "available under 469 NAC 3-006.01A. Exclude SSI-disregarded payments "
        "such as a needs-based VA pension. The annual veterans_benefits total "
        "does not identify the available portion, so only reported amounts count."
    )
    reference = "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=125"
