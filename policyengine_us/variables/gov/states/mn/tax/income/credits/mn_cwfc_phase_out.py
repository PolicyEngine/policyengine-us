from policyengine_us.model_api import *


class mn_cwfc_phase_out(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota child and working family credits phase-out amount"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0661#stat.290.0661.4",
        "https://www.revisor.mn.gov/statutes/cite/290.0671#stat.290.0671.1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cwfc-25.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1cwfc-25.pdf#page=5",
    )
    defined_for = "mn_wfc_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.credits.cwfc.phase_out
        # The credits phase out jointly over the larger of earned income and
        # adjusted gross income.
        earnings = tax_unit("eitc_earned_income", period)
        agi = tax_unit("adjusted_gross_income", period)
        income = max_(earnings, agi)
        filing_status = tax_unit("filing_status", period)
        threshold = where(
            filing_status == filing_status.possible_values.JOINT,
            p.threshold.joint,
            p.threshold.other,
        )
        excess_income = max_(0, income - threshold)
        # Schedule M1CWFC, line 13: the lower rate applies to filers with an
        # older-child amount (line 5) but no child tax credit (line 8).
        qualifying_older_children = tax_unit(
            "mn_cwfc_qualifying_older_children", period
        )
        ctc_amount = tax_unit("mn_cwfc_ctc_amount", period)
        lower_rate_applies = (qualifying_older_children > 0) & (ctc_amount == 0)
        rate = where(
            lower_rate_applies,
            p.rate.ctc_ineligible_with_qualifying_older_children,
            p.rate.main,
        )
        return excess_income * rate
