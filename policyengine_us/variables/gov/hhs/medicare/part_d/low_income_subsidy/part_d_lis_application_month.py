from policyengine_us.model_api import *


class part_d_lis_application_month(Variable):
    value_type = int
    entity = Person
    label = "First application month for Extra Help"
    definition_period = YEAR
    documentation = (
        "Month of first application in the benefit year, from 1 through 12. "
        "Zero indicates no reported application month. An undated application "
        "uses a full-year means test and award estimate when it is the only "
        "route. It does not establish an award before a dated determination."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=7",
    )
