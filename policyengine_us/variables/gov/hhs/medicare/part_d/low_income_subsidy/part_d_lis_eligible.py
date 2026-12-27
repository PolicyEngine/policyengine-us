from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    lis_residence_eligible,
)


class part_d_lis_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the Medicare Part D low-income subsidy"
    documentation = (
        "A Medicare enrollee living in the 50 states or the District of "
        "Columbia who is deemed eligible or meets the income and resource "
        "tests. Before 2024 people with income from 135% to 150% of the "
        "poverty guideline, or resources between the lower and higher "
        "limits, got a partial subsidy; this covers both."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/pdf/USCODE-2024-title42-chap7-subchapXVIII-partD-subpart2-sec1395w-114.pdf#page=3",
        # PDF pages 1-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=2",
    )
    defined_for = "medicare_enrolled"

    def formula_2006(person, period, parameters):
        in_state = lis_residence_eligible(person, period, parameters)
        if not in_state.any():
            return in_state
        deemed = person("part_d_lis_deemed_eligible", period)
        income_eligible = person("part_d_lis_income_eligible", period)
        resource_eligible = person("part_d_lis_resource_eligible", period)
        return in_state & (deemed | (income_eligible & resource_eligible))
