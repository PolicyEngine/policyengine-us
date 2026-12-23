from policyengine_us.model_api import *


class part_d_lis_application_month(Variable):
    value_type = int
    entity = Person
    label = "First application month for Extra Help"
    definition_period = YEAR
    documentation = (
        "Month of first application in the benefit year, from 1 through 12. "
        "Zero indicates no reported application month, which the model "
        "treats as January: the means test covers the full year, and an "
        "award by application starts in January, including when a dated "
        "automatic determination comes later in the year. A reported month "
        "applies only to its own year."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=7",
    )

    def formula(person, period, parameters):
        # One-year event input: an unsupplied year has no reported month.
        return 0
