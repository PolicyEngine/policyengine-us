from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ky.dcbs.ccap._family import family_total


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
        person = spm_unit.members
        child = person("ky_ccap_eligible_child", period)
        member = person("ky_ccap_is_family_member", period)
        has_eligible_child = family_total(spm_unit, period, child & member) > 0
        income_eligible = spm_unit("ky_ccap_income_eligible", period)
        activity_eligible = spm_unit("ky_ccap_activity_eligible", period)
        # Kentucky CCAP Manual MS 3580 requires family resources to remain
        # strictly less than the $1 million federal CCDF asset limit,
        # including for K-TAP families. Preserve the shared federal flag's
        # inclusive comparison by checking Kentucky's strict bound directly.
        assets = spm_unit("spm_unit_assets", period.this_year)
        asset_limit = parameters(period.this_year).gov.hhs.ccdf.asset_limit
        asset_eligible = assets < asset_limit
        # Per Kentucky CCAP Manual MS 1535, MS 2000, and MS 3580 (and DCBS
        # procedure C3.4), only explicit Protection and Permanency CCBP/CCRP
        # child-care referral cases waive the asset limit — general foster or
        # protective-services status without a child-care referral does not.
        has_ccbp_ccrp_referral = spm_unit(
            "ky_ccap_has_protection_permanency_referral", period
        )
        return (
            has_eligible_child
            & income_eligible
            & activity_eligible
            & (asset_eligible | has_ccbp_ccrp_referral)
        )
