from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.csr._income import csr_income


class MarketplaceCSRCategory(Enum):
    NONE = "None"
    AV_94 = "94 percent actuarial value"
    AV_87 = "87 percent actuarial value"
    AV_73 = "73 percent actuarial value"


class marketplace_csr_category(Variable):
    value_type = Enum
    possible_values = MarketplaceCSRCategory
    default_value = MarketplaceCSRCategory.NONE
    entity = TaxUnit
    label = "Marketplace cost-sharing reduction category"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(g)(2)",
        "https://www.ecfr.gov/current/title-45/section-156.420#p-156.420(a)",
    )

    def formula_2014(tax_unit, period, parameters):
        eligible = tax_unit("marketplace_csr_eligible", period)
        magi = csr_income(tax_unit, period, parameters)
        guideline = tax_unit("aca_fpg", period).astype(np.float64)
        # A float32 ratio can round income just above an inclusive limit
        # down to that limit. Compare against dollar cutoffs in float64.
        p = parameters(period).gov.aca.csr.income_threshold
        return select(
            [
                eligible & (magi <= guideline * p.highest_av_maximum),
                eligible & (magi <= guideline * p.middle_av_maximum),
                eligible & (magi <= guideline * p.maximum),
            ],
            [
                MarketplaceCSRCategory.AV_94,
                MarketplaceCSRCategory.AV_87,
                MarketplaceCSRCategory.AV_73,
            ],
            default=MarketplaceCSRCategory.NONE,
        )
