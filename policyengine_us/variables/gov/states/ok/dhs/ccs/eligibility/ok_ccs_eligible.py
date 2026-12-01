from policyengine_us.model_api import *


class ok_ccs_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma Child Care Subsidy eligible"
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://okrules.elaws.us/oac/340:40-7-1",
        "https://www.oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/child-care-services/ACF-118%20CCDF%20FFY%202025-2027%20For%20Oklahoma.pdf#page=23",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf",
    )

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["ok_ccs_eligible_child"]) > 0
        # Households receiving public assistance or Supplemental Security
        # Income are predetermined eligible; all other households must meet
        # the Appendix C-4 income threshold (OAC 340:40-7-1).
        predetermined = spm_unit("ok_ccs_predetermined_eligible", period)
        income_eligible = spm_unit("ok_ccs_income_eligible", period)
        activity_eligible = spm_unit("ok_ccs_activity_eligible", period)
        return (
            has_eligible_child & (predetermined | income_eligible) & activity_eligible
        )

    def formula_2024_10_01(spm_unit, period, parameters):
        eligible = ok_ccs_eligible.formula(spm_unit, period, parameters)
        within_asset_limit = spm_unit("is_ccdf_asset_eligible", period.this_year)
        person = spm_unit.members
        # Foster families are exempt from the asset test (CCDF plan section 2.2.6).
        has_eligible_foster_child = spm_unit.any(
            person("ok_ccs_eligible_child", period)
            & person("is_in_foster_care", period)
        )
        return eligible & (within_asset_limit | has_eligible_foster_child)
