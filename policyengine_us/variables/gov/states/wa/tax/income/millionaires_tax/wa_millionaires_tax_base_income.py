from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class wa_millionaires_tax_base_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Washington millionaires tax base income"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF pages 7, 9-11; section 302 is on page 9
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Session%20Laws/Senate/6346-S.SL.pdf#page=9",
        "https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=10",
    )
    defined_for = "wa_millionaires_tax_applies"

    def formula(tax_unit, period, parameters):
        agi = tax_unit("adjusted_gross_income", period)
        # Federal adjusted gross income leaves out a tax unit dependent's
        # income, so the gains and interest are the head's and spouse's too.
        lines = filer_schedule_d_lines(tax_unit, period)
        tax_exempt_interest = tax_unit_non_dep_add(
            tax_unit, period, ["tax_exempt_interest_income"]
        )

        p = parameters(period).gov.states.wa.tax.income.capital_gains
        charitable_contributions = add(tax_unit, period, ["total_charitable_donations"])
        charitable_contributions_above_exemption = max_(
            0, charitable_contributions - p.deductions.charitable.exemption
        )
        charitable_deduction = min_(
            charitable_contributions_above_exemption,
            p.deductions.charitable.cap,
        )
        # Section 302(3) excludes both gains and losses exempt under RCW 82.87.050.
        exempt = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["long_term_capital_gains_exempt_from_wa_capital_gains_tax"],
        )
        washington_capital_gains = max_(
            0, lines.line_15 - exempt - charitable_deduction
        )
        owes_washington_capital_gains_tax = tax_unit("wa_capital_gains_tax", period) > 0

        # Section 302(1) deducts "any long-term capital gains that have been
        # included in computing federal adjusted gross income", so also the part
        # that a short-term loss offsets on the federal return.
        federal_long_term_gain = max_(0, lines.line_15)
        # Section 302(2) adds back the long-term loss used in federal AGI.
        # The federal loss deduction offsets net short-term losses first. A net
        # long-term loss also offsets net short-term gain before the deduction.
        federal_loss_deduction = tax_unit("limited_capital_loss", period)
        long_term_loss_deduction = max_(
            0, federal_loss_deduction - max_(0, -lines.line_7)
        )
        long_term_loss_addback = min_(
            max_(0, -lines.line_15),
            max_(0, lines.line_7) + long_term_loss_deduction,
        )
        return (
            agi
            - federal_long_term_gain
            + long_term_loss_addback
            + tax_exempt_interest
            + washington_capital_gains * owes_washington_capital_gains_tax
        )
