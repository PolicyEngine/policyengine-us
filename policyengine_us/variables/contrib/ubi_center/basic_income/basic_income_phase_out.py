from policyengine_us.model_api import *


class basic_income_phase_out(Variable):
    value_type = float
    entity = TaxUnit
    label = "Basic income phase-out"
    definition_period = YEAR
    unit = USD

    def formula(tax_unit, period, parameters):
        basic_income = add(tax_unit, period, ["basic_income_before_phase_out"])
        bi = parameters(period).gov.contrib.ubi_center.basic_income
        if bi.taxable:
            return 0
        p = bi.phase_out
        agi = tax_unit("adjusted_gross_income", period)
        filing_status = tax_unit("filing_status", period)
        threshold = p.threshold[filing_status]
        # A percentage of the tax unit's poverty guideline raises the
        # threshold (and, for a range, its end by the same amount).
        fpg_addition = p.fpg_percent * tax_unit("tax_unit_fpg", period)
        income_over_threshold = max_(0, agi - threshold - fpg_addition)
        # Phase out as a rate above the threshold if selected.
        if p.by_rate:
            return min_(income_over_threshold * p.rate, basic_income)
        # Otherwise phase out linearly until the end of the region. A range
        # with no width (the end at or below the threshold) is a cliff: the
        # full basic income at or below the threshold, none above it.
        phase_out_width = p.end[filing_status] - threshold
        has_width = phase_out_width > 0
        safe_width = where(has_width, phase_out_width, 1)
        pct_phase_out = where(
            has_width,
            min_(income_over_threshold / safe_width, 1),
            income_over_threshold > 0,
        )
        return basic_income * pct_phase_out
