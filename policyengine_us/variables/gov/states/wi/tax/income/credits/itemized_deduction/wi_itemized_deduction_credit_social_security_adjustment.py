from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.taxable_ss_magi import (
    taxable_ss_magi_before_floor,
)


class wi_itemized_deduction_credit_social_security_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Change in taxable Social Security for Wisconsin's itemized deduction credit"
    )
    unit = USD
    documentation = (
        "How much the direct Schedule I differences change the Social "
        "Security benefits in federal adjusted gross income as computed for "
        "Wisconsin."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/86",
        # Part I: a change in income may change the Social Security benefits
        # includable in federal adjusted gross income.
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleI-Inst.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.social_security.taxability
        gross_ss = tax_unit("tax_unit_social_security_for_taxability", period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        cohabitating = tax_unit("cohabitating_spouses", period)
        base = where(
            separate & cohabitating,
            p.threshold.base.separate_cohabitating,
            p.threshold.base.main[filing_status],
        )
        adjusted_base = where(
            separate & cohabitating,
            p.threshold.adjusted_base.separate_cohabitating,
            p.threshold.adjusted_base.main[filing_status],
        )

        def taxable_social_security(magi):
            # tax_unit_taxable_social_security, with this modified AGI.
            combined = magi + p.combined_income_ss_fraction * gross_ss
            tier_1 = min_(
                p.rate.base.benefit_cap * gross_ss,
                p.rate.base.excess * max_(0, combined - base),
            )
            bracket = min_(tier_1, p.rate.additional.bracket * (adjusted_base - base))
            tier_2 = min_(
                p.rate.additional.excess * max_(0, combined - adjusted_base) + bracket,
                p.rate.additional.benefit_cap * gross_ss,
            )
            return select(
                [combined < base, combined < adjusted_base],
                [0, tier_1],
                default=tier_2,
            )

        # Section 86 adds half the benefits to signed modified AGI.
        # taxable_ss_magi floors a computed MAGI at zero, so use the value
        # before that floor; a supplied MAGI stays as supplied.
        simulation = tax_unit.simulation
        magi_holder = simulation.get_holder("taxable_ss_magi")
        if period in magi_holder.get_input_periods(simulation.branch_name):
            magi = tax_unit("taxable_ss_magi", period)
        else:
            magi = taxable_ss_magi_before_floor(tax_unit, period, parameters)
        adjustment = tax_unit("wi_itemized_deduction_credit_income_adjustment", period)
        # Both evaluations use the same signed MAGI, so the change stays
        # continuous as MAGI crosses zero. A zero direct difference returns
        # exactly zero even if rounding differs.
        return where(
            adjustment == 0,
            0,
            taxable_social_security(magi + adjustment) - taxable_social_security(magi),
        )
