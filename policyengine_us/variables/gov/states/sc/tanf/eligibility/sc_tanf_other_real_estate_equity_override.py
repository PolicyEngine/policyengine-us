from policyengine_us.model_api import *


class sc_tanf_other_real_estate_equity_override(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina TANF non-homestead real estate equity override"
    documentation = (
        "Optional non-negative annual unit-level non-homestead real estate "
        "equity override for a South Carolina TANF assistance unit. Leave "
        "unset (default -1) to use the unit's prorated share of "
        "household_other_real_estate_equity; set to 0 or a positive amount "
        "to override for that unit without affecting other households."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.SC
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20114.pdf#page=211",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=91",
        "https://dss.sc.gov/media/bxwc1jdj/tanf-policy-manual-volume-67-final.pdf#page=100",
    )

    def formula(spm_unit, period, parameters):
        # Return sentinel -1 for any year without an explicit input so Core
        # does not carry forward an earlier year's override.
        return np.full(spm_unit.count, -1.0, dtype=np.float32)
