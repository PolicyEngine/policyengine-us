from policyengine_us.model_api import *


class mt_eitc_section_501d_income(Variable):
    value_type = float
    entity = Person
    label = "Section 501(d) income included in federal EITC earned income"
    documentation = (
        "The portion of dividends from a section 501(d) agricultural "
        "organization already included in earned income for the federal EITC."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0180/0150-0300-0230-0180.html"
    defined_for = StateCode.MT
