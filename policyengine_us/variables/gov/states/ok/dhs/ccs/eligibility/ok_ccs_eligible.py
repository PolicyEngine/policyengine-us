from policyengine_us.model_api import *


class ok_ccs_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma Child Care Subsidy eligible"
    documentation = (
        "Use ok_ccs_certified_assets to enter the countable resources certified "
        "when the family applies or renews. The asset test uses that amount "
        "during the 12-month eligibility period. If no certification is supplied "
        "for that period, it uses spm_unit_assets as countable resources, excluding "
        "the primary home."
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

    def formula_2021_10_01(spm_unit, period, parameters):
        within_asset_limit = spm_unit("is_ccdf_asset_eligible", period.this_year)
        # Use the most recent certification in the annual eligibility period.
        # Visiting the oldest month first lets a new determination supersede it.
        for months_ago in range(11, -1, -1):
            month = period.offset(-months_ago, MONTH)
            certified_assets = spm_unit("ok_ccs_certified_assets", month)
            asset_limit = parameters(month).gov.hhs.ccdf.asset_limit
            within_asset_limit = where(
                certified_assets >= 0,
                certified_assets <= asset_limit,
                within_asset_limit,
            )

        person = spm_unit.members
        eligible_child = person("ok_ccs_eligible_child", period)
        exemption = person("ok_ccs_financial_exemption", period)
        exemption_type = exemption.possible_values
        income_and_asset_exempt = spm_unit.any(
            eligible_child
            & (
                person("is_in_foster_care", period)
                | (exemption == exemption_type.ADOPTED_FROM_FOSTER_CARE)
                | (exemption == exemption_type.NONPARENT_CARETAKER)
            )
        )
        asset_waiver = spm_unit.any(
            eligible_child
            & (exemption == exemption_type.PROTECTIVE_SERVICES_ASSET_WAIVER)
        )

        predetermined = spm_unit("ok_ccs_predetermined_eligible", period)
        income_eligible = spm_unit("ok_ccs_income_eligible", period)
        activity_eligible = spm_unit("ok_ccs_activity_eligible", period)
        return (
            spm_unit.any(eligible_child)
            & activity_eligible
            & (predetermined | income_eligible | income_and_asset_exempt)
            & (within_asset_limit | income_and_asset_exempt | asset_waiver)
        )
