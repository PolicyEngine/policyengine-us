from policyengine_us.model_api import *


class hi_tanf_work_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Exempt from Hawaii TANF work requirements by the agency's decision"
    definition_period = MONTH
    # HAR 17-656.1-2, PDF pages 5-7
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=5"
    )
    defined_for = StateCode.HI
    documentation = (
        "Enter true for an adult whom the agency exempts from work, such as a "
        "certified caregiver or the single parent of an infant under six months. "
        "Age, disability, SSI and SSDI are taken from their own entries."
    )
