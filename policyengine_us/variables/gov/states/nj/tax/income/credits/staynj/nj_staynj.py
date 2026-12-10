from policyengine_us.model_api import *


class nj_staynj(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey Stay NJ Property Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # N.J.S.A. 54:4-8.75c (P.L. 2024, c. 88, s. 2): 50 percent of property
        # taxes, up to the maximum
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF#page=2",
        # N.J.S.A. 54:4-8.75d(b) (P.L. 2024, c. 88, s. 3): less ANCHOR and
        # Senior Freeze
        "https://pub.njleg.state.nj.us/Bills/2024/PL24/88_.PDF#page=4",
        # FY2027 Appropriations Act: third-quarter-only benefit in 2026 and
        # tax year 2025 terms
        "https://pub.njleg.state.nj.us/Bills/2026/AL26/27_.PDF#page=261",
        "https://www.nj.gov/treasury/taxation/staynj/index.shtml",
    )
    defined_for = "nj_staynj_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nj.tax.income.credits.staynj

        # Get property taxes paid
        property_taxes = add(tax_unit, period, ["real_estate_taxes"])

        # The FY2027 Appropriations Act made the tax year 2025 maximum
        # income-tiered, with upper-inclusive bands ("not in excess of").
        income = tax_unit("nj_property_tax_relief_income", period)
        max_benefit = p.max_benefit.calc(income, right=True)

        # Per P.L. 2024 c.88: Stay NJ = max(min(property_taxes * rate, max_benefit) - ANCHOR - Senior Freeze, 0)
        target_benefit = min_(property_taxes * p.rate, max_benefit)

        # Subtract ANCHOR and Senior Freeze benefits
        anchor_benefit = tax_unit("nj_anchor", period)
        senior_freeze = tax_unit("nj_capped_senior_freeze", period)
        annual_benefit = max_(target_benefit - anchor_benefit - senior_freeze, 0)

        # Only some quarterly installments are paid in some years.
        return annual_benefit * p.payment_share
