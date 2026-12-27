from policyengine_us.model_api import *


class amt_separate_addition(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "AMT taxable income separate addition"
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/55#d_2",
        # Line 4, married filing separately
        "https://www.irs.gov/pub/irs-prior/i6251--2025.pdf#page=9",
    )

    def formula(tax_unit, period, parameters):
        # 26 U.S.C. 55(d)(2) figures the increase on alternative minimum
        # taxable income "determined without regard to this sentence", so
        # with every other AMT adjustment, such as the refund and section 68
        # lines.
        amt_inc = tax_unit("amt_income_before_separate_addition", period)
        p = parameters(period).gov.irs.income.amt.exemption
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        exemption = p.amount[filing_status]
        # The addition is the phase-out rate times the income above the point
        # where the phase-out uses up the exemption (the phase-out start plus
        # the exemption over the rate), up to the exemption. That equals the
        # phase-out beyond the exemption, which needs no division by the rate.
        excess = max_(0, amt_inc - p.phase_out.start[filing_status])
        phase_out = p.phase_out.rate * excess
        return separate * min_(exemption, max_(0, phase_out - exemption))
