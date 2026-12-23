from policyengine_us.model_api import *


class part_d_lis_application_month(Variable):
    value_type = int
    entity = Person
    label = "First application month for Extra Help"
    definition_period = YEAR
    default_value = 1
    documentation = (
        "Month of first application in the benefit year, from 1 to 12. January "
        "also represents a full-year determination. A later month sets the "
        "income test window and prorates an application-based first award."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=7",
    )
