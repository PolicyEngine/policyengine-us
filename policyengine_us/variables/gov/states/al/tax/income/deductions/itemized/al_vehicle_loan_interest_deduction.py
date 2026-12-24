from policyengine_us.model_api import *


class al_vehicle_loan_interest_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama qualified vehicle loan interest deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Schedule A line 11c, for 2025 through 2028: interest on a loan used "
        "to purchase a qualified vehicle, up to a cap, phased out on Alabama "
        "adjusted gross income."
    )
    reference = (
        # Code of Alabama Section 40-18-15(a)(2)
        "https://alison.legislature.state.al.us/code-of-alabama?section=40-18-15",
        # 2025 Form 40 booklet: Schedule A line 11c and the Qualified Vehicle
        # Loan Interest Worksheet, PDF pages 20, 31
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(tax_unit, period, parameters):
        # Alabama allows the interest that 26 U.S.C. 163 allows, so the years,
        # the cap and the phase-out amounts are the federal parameters. The
        # booklet's worksheet has the same amounts.
        p = parameters(period).gov.irs.deductions.auto_loan_interest
        if not p.in_effect:
            return 0
        # Worksheet lines 1 and 2.
        interest = tax_unit(
            "tax_unit_qualified_passenger_vehicle_loan_interest", period
        )
        capped_interest = min_(interest, p.cap)
        # Line 3 is Form 40 line 10, Alabama adjusted gross income. The federal
        # deduction uses federal modified adjusted gross income here.
        al_agi = tax_unit("al_agi", period)
        # Line 4.
        filing_status = tax_unit("filing_status", period)
        phase_out_start = p.phase_out.start[filing_status]
        # Lines 5 to 7.
        excess = max_(al_agi - phase_out_start, 0)
        increments = np.ceil(excess / p.phase_out.increment)
        phase_out_amount = increments * p.phase_out.step
        # Line 8.
        return max_(capped_interest - phase_out_amount, 0)
