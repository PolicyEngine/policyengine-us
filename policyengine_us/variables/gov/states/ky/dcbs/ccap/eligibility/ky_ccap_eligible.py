from policyengine_us.model_api import *


class ky_ccap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky CCAP"
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=6",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-20.pdf",
    )

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["ky_ccap_eligible_child"]) > 0
        income_eligible = spm_unit("ky_ccap_income_eligible", period)
        activity_eligible = spm_unit("ky_ccap_activity_eligible", period)
        # The federal asset limit applies to CCAP, including K-TAP families.
        # Protection and Permanency cases can qualify for an asset waiver.
        asset_eligible = spm_unit("is_ccdf_asset_eligible", period.this_year)
        person = spm_unit.members
        is_protection_permanency = spm_unit.any(
            person("is_in_foster_care", period)
            | person("receives_or_needs_protective_services", period.this_year)
        )
        return (
            has_eligible_child
            & income_eligible
            & activity_eligible
            & (asset_eligible | is_protection_permanency)
        )
