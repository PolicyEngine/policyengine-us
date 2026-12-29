from policyengine_us.model_api import *


class il_ccap_family_assets(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP family assets at the most recent determination"
    defined_for = StateCode.IL
    reference = "https://idec.illinois.gov/content/dam/soi/en/web/idec/documents/policies/ACF-118%20CCDF%20FFY%202025-2027%20For%20Illinois%20Amend%202.pdf#page=32"
    unit = USD
    quantity_type = STOCK
    documentation = (
        "Supply the CCAP family's certified assets for each service month "
        "until redetermination if family membership or assets differ from "
        "the annual SPM unit estimate. For example, a parent's partner who isn't "
        "the child's parent is outside the family, but the estimate counts that "
        "partner's assets. If they are over the limit, the family gets nothing "
        "unless its own assets are entered here."
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents at the federal ceiling.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        determination = spm_unit("il_ccap_determination_date", period)
        current = spm_unit("spm_unit_assets", period.this_year)
        # A certification crossing January keeps the preceding year's stock.
        prior = determination.astype("datetime64[Y]") == np.datetime64(
            str(period.start.year - 1), "Y"
        )
        if prior.any():
            return where(prior, spm_unit("spm_unit_assets", period.last_year), current)
        return current
