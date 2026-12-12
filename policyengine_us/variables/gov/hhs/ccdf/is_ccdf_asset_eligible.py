from policyengine_us.model_api import *


class is_ccdf_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Asset eligibility for CCDF"
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/9858n#4_B",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(2)(ii)",
    )

    def formula(spm_unit, period, parameters):
        assets = spm_unit("spm_unit_assets", period)
        p_asset_limit = parameters(period).gov.hhs.ccdf.asset_limit
        return assets <= p_asset_limit
