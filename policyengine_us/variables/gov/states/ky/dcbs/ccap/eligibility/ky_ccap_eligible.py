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
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLVIII.pdf#page=85",
    )

    def formula(spm_unit, period, parameters):
        has_eligible_child = add(spm_unit, period, ["ky_ccap_eligible_child"]) > 0
        income_eligible = spm_unit("ky_ccap_income_eligible", period)
        activity_eligible = spm_unit("ky_ccap_activity_eligible", period)
        # Kentucky CCAP Manual MS 3580 requires family resources to remain
        # strictly less than the $1 million federal CCDF asset limit,
        # including for K-TAP families. Preserve the shared federal flag's
        # inclusive comparison by checking Kentucky's strict bound directly.
        assets = spm_unit("spm_unit_assets", period.this_year)
        asset_limit = parameters(period.this_year).gov.hhs.ccdf.asset_limit
        asset_eligible = assets < asset_limit
        # Per Kentucky CCAP Manual MS 1535 and MS 2000 (and 922 KAR 2:160
        # §§ 4(5) and 5), only Protection and Permanency protective/preventive
        # referral cases (CCBP/CCRP) waive the asset test — foster status
        # alone without a qualifying protective-services referral does not.
        person = spm_unit.members
        has_protective_services_referral = spm_unit.any(
            person("receives_or_needs_protective_services", period.this_year)
        )
        return (
            has_eligible_child
            & income_eligible
            & activity_eligible
            & (asset_eligible | has_protective_services_referral)
        )
