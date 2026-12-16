from policyengine_us.model_api import *


class nd_tanf_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Countable non-homestead real estate equity for North Dakota TANF"
    documentation = (
        "Defaults to household non-homestead real estate equity. Supply the unit's "
        "available, nonexempt equity after reasonable liquidation costs when it differs."
    )
    definition_period = YEAR
    unit = USD
    quantity_type = STOCK
    reference = (
        # N.D.A.C. §§ 75-02-01.2-21 to -23, PDF pages 17-20.
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=17",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm",
    )
    defined_for = StateCode.ND

    def formula(spm_unit, period, parameters):
        return spm_unit.household("household_other_real_estate_equity", period)
