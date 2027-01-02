from policyengine_us.model_api import *


class co_ccap_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Asset eligibility for Colorado CCAP at a review"
    documentation = (
        "Supply the total countable assets of the CCAP family as spm_unit_assets. "
        "Separately reported bank, stock and bond balances can establish that "
        "the family exceeds the cap even if the total is omitted."
    )
    reference = (
        # 8 CCR 1403-1 3.111(H)(5)(c) and 3.113(A)(1)(d), PDF pages 46 and 59
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=46",
    )

    def formula(spm_unit, period, parameters):
        year = period.this_year
        liquid_assets = add(
            spm_unit, year, ["bank_account_assets", "stock_assets", "bond_assets"]
        )
        asset_limit = parameters(year).gov.hhs.ccdf.asset_limit
        total_eligible = spm_unit("is_ccdf_asset_eligible", year)
        # The liquid balance is part of the total, so check both without adding them.
        return where(
            parameters(period).gov.states.co.ccap.asset_test_in_effect,
            total_eligible & (np.round(liquid_assets, 2) <= asset_limit),
            True,
        )
