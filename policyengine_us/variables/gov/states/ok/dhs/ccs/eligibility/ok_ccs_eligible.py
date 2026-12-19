from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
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
        # Use the federal ceiling's history, including before the FFY 2022 plan.
        within_asset_limit = spm_unit("is_ccdf_asset_eligible", period.this_year)
        for month, certified_assets in certifications(spm_unit, period):
            asset_limit = parameters.gov.hhs.ccdf.asset_limit(month.start)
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
