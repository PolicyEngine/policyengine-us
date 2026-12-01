from policyengine_us.model_api import *


class va_educational_assistance_cash(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "VA education cash included in educational assistance"
    documentation = (
        "Cash VA education payments already included in educational_assistance "
        "because SNAP excludes them under 7 CFR 273.9(c)(3). Enter that cash "
        "portion here for the Schedule A sales tax tables, the Oregon retirement "
        "income credit, Tennessee elderly property tax relief, and the Wisconsin "
        "homestead credit. This input identifies part of an existing payment."
    )
    reference = (
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=5",
        "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.9#p-273.9(c)(3)",
    )
    unit = USD
