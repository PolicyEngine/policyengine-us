from policyengine_us.model_api import *


class mn_homestead_credit_refund_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Property taxes used for the Minnesota Homestead Credit Refund"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290A.03",
        # PDF pages 9, 14-23.
        "https://www.revenue.state.mn.us/sites/default/files/2026-06/m1pr-inst-25.pdf#page=9",
        "https://www.revenue.state.mn.us/sites/default/files/2026-06/m1pr-25.pdf#page=2",
        "https://www.revenue.state.mn.us/sites/default/files/2026-03/m1prsr-25.pdf#page=1",
    )

    def formula_2023(tax_unit, period, parameters):
        # Minn. Stat. § 290A.03, subd. 13 uses taxes payable the following year.
        qualified = tax_unit(
            "mn_homestead_credit_refund_qualified_property_taxes", period
        )
        # Line 14 uses only current home use. Schedule M1PR-SR separately
        # compares years and adjusts for improvements.
        current = tax_unit("mn_special_refund_current_property_taxes", period)
        share = tax_unit("mn_special_refund_current_home_use_fraction", period)
        # Recover statement cents before applying the unrounded share.
        # Line 14 then rounds the home-use amount to whole dollars.
        cents = current.astype(np.float64) * 100
        whole_cents = np.rint(cents)
        represents_cents = (whole_cents / 100).astype(current.dtype) == current
        bill_cents = where(represents_cents, whole_cents, cents)
        share = share.astype(np.float64)
        home_share = where(share >= 0, min_(share, 1), 1)
        home_bill = np.floor(bill_cents * home_share + 0.5) / 100
        paid = add(tax_unit, period, ["real_estate_taxes"])
        return where(qualified >= 0, qualified, where(current >= 0, home_bill, paid))
