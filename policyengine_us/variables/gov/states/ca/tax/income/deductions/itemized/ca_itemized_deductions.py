from policyengine_us.model_api import *


class ca_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "California itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.ftb.ca.gov/forms/2021/2021-540-ca-instructions.html",
        "https://www.ftb.ca.gov/forms/2022/2022-540-ca-instructions.html",
        "https://www.ftb.ca.gov/forms/2025/2025-540-ca-instructions.html",
    )
    defined_for = StateCode.CA

    def formula(tax_unit, period, parameters):
        itm_deds_max = tax_unit("ca_itemized_deductions_pre_limitation", period)
        # compute high-AGI limit on itemized deductions
        p = parameters(period).gov.states.ca.tax.income.deductions.itemized
        # ... determine part of itemized deductions subject to limit
        excluded_itm_deds = add(tax_unit, period, p.limit.excluded_deductions)
        included_itm_deds = p.limit.ded_fraction * max_(
            0, itm_deds_max - excluded_itm_deds
        )
        # ... determine limit amount
        # Schedule CA uses Form 540 line 13, before state adjustments.
        agi = tax_unit("ca_federal_agi", period)
        filing_status = tax_unit("ca_filing_status", period)
        agi_threshold = p.limit.agi_threshold[filing_status]
        agi_limit = p.limit.agi_fraction * max_(0, agi - agi_threshold)
        limit_amount = min_(included_itm_deds, agi_limit)
        # return limited itemized deductions
        return max_(0, itm_deds_max - limit_amount)
