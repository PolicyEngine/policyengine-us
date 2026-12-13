from policyengine_us.model_api import *


class ssi_section_1619a_continuing_recipient(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "SSI section 1619(a) continuing recipient"
    documentation = (
        "Whether the person was eligible for a regular SSI benefit or a "
        "federally administered State supplementary payment in an earlier "
        "month of a period of eligibility that has not terminated. Section "
        "1619(a) keeps such a person disabled for SSI while their earnings "
        "exceed the substantial gainful activity amount, as long as they "
        "still have the disabling impairment and meet the nondisability "
        "requirements."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382h/#a-1",
        "https://www.ecfr.gov/current/title-20/section-416.262#p-416.262(a)",
    )
