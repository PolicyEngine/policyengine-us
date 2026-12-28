from policyengine_us.model_api import *


class in_is_first_year_child_other_reason(Variable):
    value_type = bool
    entity = Person
    label = "Indiana first year of additional exemption eligibility for a reason other than birth"
    documentation = (
        "Whether this is the first taxable year in which any taxpayer could claim "
        "Indiana's additional dependent child exemption for this child, for a reason "
        "other than the child's birth during the year. An example is the adoption of "
        "a child whom no taxpayer could previously claim for the additional exemption."
    )
    definition_period = YEAR
    default_value = False
    reference = (
        "https://iga.in.gov/laws/2024/ic/titles/6#6-3-1-3.5",  # (a)(5)(A)
        "https://www.in.gov/dor/files/ib117.pdf#page=4",
    )
