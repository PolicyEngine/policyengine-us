from policyengine_us.model_api import *


class hi_ccap_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Asset eligibility for Hawaii CCAP"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19"

    def formula(spm_unit, period, parameters):
        return spm_unit("is_ccdf_asset_eligible", period.this_year)

    def formula_2021_08_06(spm_unit, period, parameters):
        assets = spm_unit.household("hi_ccap_countable_assets", period.this_year)
        limit = parameters(period).gov.states.hi.bessd.ccap.asset_limit
        return spm_unit("is_ccdf_asset_eligible", period.this_year) & (assets < limit)
