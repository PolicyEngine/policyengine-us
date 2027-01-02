from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.part_d.low_income_subsidy._part_d_lis_deeming import (
    facility_medicaid_enrolled,
    full_benefit_medicaid_enrolled,
    reported_msp_participation,
)


class part_d_lis_automatic_enrollment(Variable):
    value_type = bool
    entity = Person
    label = "Current automatic route to Extra Help"
    documentation = (
        "Full-benefit Title XIX Medicaid enrollment, Medicaid payment for a "
        "Medicare enrollee's care in a facility, SSI receipt, or reported "
        "participation in the Qualified Medicare Beneficiary, Specified "
        "Low-Income Medicare Beneficiary, or Qualifying Individual program. "
        "Before 2015, supplied Medicaid enrollment stands in for Title XIX "
        "enrollment, subject to supplied federal immigration eligibility "
        "and state-only coverage indicators. "
        "A supplied positive msp payment indicates participation in the year."
    )
    definition_period = YEAR
    reference = (
        # PDF pages 1-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title20-vol2/pdf/CFR-2025-title20-vol2-part418-subpartD.pdf#page=3",
    )

    def formula_2006(person, period, parameters):
        medicaid = full_benefit_medicaid_enrolled(
            person, period
        ) | facility_medicaid_enrolled(person, period)
        ssi = add(person, period, ["ssi"]) > 0
        msp = reported_msp_participation(person, period)
        return medicaid | ssi | msp
