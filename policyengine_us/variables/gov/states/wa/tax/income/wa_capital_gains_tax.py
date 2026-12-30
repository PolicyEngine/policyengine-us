from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.capital_gains.filer_schedule_d_lines import (
    filer_schedule_d_lines,
)


class wa_capital_gains_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Washington capital gains tax"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.87.020",  # (1), (3)
        "https://dor.wa.gov/taxes-rates/other-taxes/capital-gains-tax/frequently-asked-questions-about-washingtons-capital-gains-tax",
    )

    def formula(tax_unit, period, parameters):
        in_effect = parameters(period).gov.states.wa.tax.income.in_effect
        if in_effect:
            p = parameters(period).gov.states.wa.tax.income.capital_gains
            # The tax is on each individual's (and spouses' combined) long-term
            # capital gains from the federal return. A tax unit dependent's
            # gains are on the dependent's own return. Schedule D line 15
            # includes capital gain distributions from mutual funds, which the
            # Department of Revenue counts too.
            # RCW 82.87.020(1)(a) and (h) take exempt gains and losses out.
            exempt = tax_unit_non_dep_add(
                tax_unit,
                period,
                ["long_term_capital_gains_exempt_from_wa_capital_gains_tax"],
            )
            ltcg = filer_schedule_d_lines(tax_unit, period).line_15 - exempt
            # Deduct charitable contributions.
            charitable_contributions = add(
                tax_unit, period, ["total_charitable_donations"]
            )
            charitable_contributions_above_exemption = max_(
                0, charitable_contributions - p.deductions.charitable.exemption
            )
            charitable_deduction = min_(
                charitable_contributions_above_exemption,
                p.deductions.charitable.cap,
            )
            # Get base after standard and charitable deductions.
            taxable_ltcg = max_(0, ltcg - charitable_deduction - p.deductions.standard)
            if p.rate.flat_applies:
                return taxable_ltcg * p.rate.flat
            return p.rate.incremental.calc(taxable_ltcg)
        return 0
