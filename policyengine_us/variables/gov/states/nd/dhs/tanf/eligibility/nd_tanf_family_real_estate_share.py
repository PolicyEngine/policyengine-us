from policyengine_us.model_api import *


class nd_tanf_family_real_estate_share(Variable):
    value_type = float
    entity = TaxUnit
    label = "Reported family share of North Dakota TANF real estate equity"
    documentation = (
        "Fraction from 0 to 1 of the SPM unit's countable equity owned by this "
        "parent-child tax unit for this year. Reported shares must sum to one. "
        "An omitted share (-1) counts as zero, so a sole owner can enter 1. "
        "If shares are invalid or incomplete and equity counts in any month, "
        "the unit keeps one budget for the year."
    )
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.ND
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_05_10.htm"

    def formula(tax_unit, period, parameters):
        return tax_unit.filled_array(-1)
