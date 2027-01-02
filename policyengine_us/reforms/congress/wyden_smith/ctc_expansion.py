from policyengine_core.periods import period as period_

from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.ctc.refundable.ctc_phase_in import (
    compute_ctc_phase_in,
)


def create_ctc_expansion() -> Reform:
    class ctc_phase_in_relevant_earnings(Variable):
        def formula(tax_unit, period, parameters):
            p = parameters(period)
            ctc = p.gov.irs.credits.ctc
            wyden_smith = p.gov.contrib.congress.wyden_smith
            # Compare prior earnings with the ACTC worksheet, which has
            # its own election for excluded Medicaid waiver payments.
            earnings = tax_unit("actc_earned_income", period)
            if wyden_smith.actc_lookback:
                earnings = max_(
                    earnings, tax_unit("tax_unit_earned_income_last_year", period)
                )
            earnings_over_threshold = max_(
                0, earnings - ctc.refundable.phase_in.threshold
            )
            rate = ctc.refundable.phase_in.rate
            if wyden_smith.per_child_actc_phase_in:
                rate = rate * tax_unit("ctc_qualifying_children", period)
            return earnings_over_threshold * rate

    class ctc_phase_in(Variable):
        def formula(tax_unit, period, parameters):
            wyden_smith = parameters(period).gov.contrib.congress.wyden_smith
            # H.R. 7024 section 101 multiplies both branches by the child count.
            return compute_ctc_phase_in(
                tax_unit,
                period,
                parameters,
                per_child_payroll=wyden_smith.per_child_actc_phase_in,
            )

    class refundable_ctc(Variable):
        value_type = float
        entity = TaxUnit
        label = "refundable CTC"
        unit = USD
        documentation = "The portion of the Child Tax Credit that is refundable."
        definition_period = YEAR
        reference = (
            "https://uscode.house.gov/us/usc/t26/s24/",
            # PDF pages 3-4 and 6-7: H.R. 7024 (engrossed in House), Secs. 101 and 104
            "https://www.congress.gov/118/bills/hr7024/BILLS-118hr7024eh.pdf#page=3",
        )

        def formula(tax_unit, period, parameters):
            # This line corresponds to "the credit which would be allowed under this section [the CTC section]"
            # without regard to this subsection [the refundability section] and the limitation under
            # section 26(a) [the section that limits the amount of the non-refundable CTC to tax liability].
            # This is the full CTC. This is then limited to the maximum refundable amount per child as per the
            # TCJA provision.

            p_ctc = parameters(period).gov.irs.credits.ctc

            maximum_amount = tax_unit("ctc_refundable_maximum", period)

            if p_ctc.refundable.fully_refundable:
                reduction = tax_unit("ctc_phase_out", period)
                return max_(0, maximum_amount - reduction)

            total_ctc = tax_unit("ctc", period)
            maximum_refundable_ctc = min_(maximum_amount, total_ctc)

            tax_increase = tax_unit("ctc_phase_in", period)
            limiting_tax = tax_unit("ctc_limiting_tax_liability", period)
            ctc_capped_by_tax = min_(total_ctc, limiting_tax)
            ctc_capped_by_increased_tax = min_(total_ctc, limiting_tax + tax_increase)
            amount_ctc_would_increase = ctc_capped_by_increased_tax - ctc_capped_by_tax
            refundable_amount = min_(maximum_refundable_ctc, amount_ctc_would_increase)

            # The bill's CTC changes amend section 24(h) and leave section
            # 24(d)(3) in place: no refundable CTC for filers electing a
            # section 911 exclusion.
            barred = tax_unit("refundable_ctc_barred_by_section_911_exclusion", period)
            return where(barred, 0, refundable_amount)

    class reform(Reform):
        def apply(self):
            self.update_variable(ctc_phase_in_relevant_earnings)
            self.update_variable(ctc_phase_in)
            self.update_variable(refundable_ctc)

    return reform


def create_ctc_expansion_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_ctc_expansion()

    # Check each year of the lookahead window

    p = parameters.gov.contrib.congress.wyden_smith

    reform_active = False
    current_period = period_(period)

    for i in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).actc_lookback or p(current_period).per_child_actc_phase_in:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_ctc_expansion()
    else:
        return None


ctc_expansion = create_ctc_expansion_reform(None, None, bypass=True)
