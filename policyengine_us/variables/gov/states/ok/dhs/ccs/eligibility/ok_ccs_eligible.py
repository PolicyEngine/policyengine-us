from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility._determination import (
    income_test_waived,
    meets_nonincome_tests,
)


class ok_ccs_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma Child Care Subsidy eligible"
    documentation = (
        "Use ok_ccs_certified_assets to enter the countable resources certified "
        "when the family applies or renews. The asset test uses that amount "
        "during the 12-month eligibility period. If no certification is supplied "
        "for that period, report spm_unit_assets net of primary home equity. "
        "The calculation does not subtract home equity from either input."
    )
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://okrules.elaws.us/oac/340:40-7-1",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/child-care-services/ChildCareandDevelopmentFundPlanforOklahomaFFY2022-2024_ccs_07062021.pdf#page=71",
        "https://www.oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/child-care-services/ACF-118%20CCDF%20FFY%202025-2027%20For%20Oklahoma.pdf#page=23",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf",
    )

    def formula(spm_unit, period, parameters):
        income_eligible = spm_unit("ok_ccs_income_eligible", period)
        return meets_nonincome_tests(spm_unit, period, parameters) & (
            income_eligible | income_test_waived(spm_unit, period)
        )
