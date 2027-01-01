from policyengine_us.model_api import *


class mn_amt(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota alternative minimum tax (AMT)"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.091#stat.290.091.3",
        "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1mt_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1mt_22.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2026-07/m1mt-25.pdf",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        taxinc = tax_unit("mn_amt_taxable_income", period)
        # calculate gross AMT amount
        filing_status = tax_unit("filing_status", period)
        p = parameters(period).gov.states.mn.tax.income
        excess_taxinc = max_(0, taxinc - p.amt.income_threshold[filing_status])
        # Minn. Stat. 290.091, subd. 3(b): the exemption phases out under
        # IRC 55(d)(2) at 25%, and IRC 55(d)(4), which sets the federal 50%
        # rate from 2026, does not apply.
        fractional_taxinc = excess_taxinc * p.amt.phase_out_rate
        fractional_threshold = p.amt.fractional_income_threshold[filing_status]
        taxinc_amount = max_(0, fractional_threshold - fractional_taxinc)
        net_taxinc = max_(0, taxinc - taxinc_amount)
        amt_gross = net_taxinc * p.amt.rate
        # calculate net AMT amount
        # Candidate: us-mn:amt-regular-tax-after-credits
        # Minn. Stat. 290.091, subd. 2(d): the regular tax is "reduced by the
        # sum of the nonrefundable credits allowed under this chapter".
        # Schedule M1MT, line 28, takes the tax before those credits.
        basic_tax = tax_unit("mn_basic_tax", period)
        nonrefundable_credits = tax_unit("mn_non_refundable_credits", period)
        # The statute sets no floor at zero here. The credits come off the
        # whole tax once more later, so a floor would let the total fall
        # below the tentative minimum tax.
        regular_tax = basic_tax - nonrefundable_credits
        return where(amt_gross > 0, max_(0, amt_gross - regular_tax), 0)
