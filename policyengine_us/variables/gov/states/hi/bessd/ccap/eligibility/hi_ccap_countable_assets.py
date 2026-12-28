from policyengine_us.model_api import *


class hi_ccap_countable_assets(Variable):
    value_type = float
    entity = Household
    definition_period = YEAR
    quantity_type = STOCK
    unit = USD
    label = "Net countable household assets for Hawaii CCAP"
    documentation = (
        "Household assets less liabilities, excluding equity in the usual "
        "residence and one vehicle. Supply this balance if SPM unit assets "
        "are not already net of those exclusions. The default sums the "
        "units' countable balances without deducting equity a second time."
    )
    defined_for = StateCode.HI
    # HAR 17-798.3-2 and -9(b)(2), PDF pages 11 and 19.
    reference = "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=11"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents near the limit for both reported and computed stocks.
        self.dtype = np.float64

    def formula(household, period, parameters):
        # Group aggregation apportions each unit across its members.
        return np.round(add(household, period, ["spm_unit_assets"]), 2)
