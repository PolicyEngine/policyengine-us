from policyengine_us.model_api import *


class mn_property_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota property tax deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Before 2019, real estate taxes limited by the federal SALT cap. "
        "From 2019, combined qualifying real estate and personal property taxes "
        "are floored at zero and limited by the Minnesota cap for the filing status."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0122#stat.290.0122.3",
        # Laws 2019, First Special Session, chapter 6, article 1, section 16
        "https://www.revisor.mn.gov/laws/2019/1/Session+Law/Chapter/6/",
        "https://www.revenue.state.mn.us/sites/default/files/2025-12/m1sa-25_0.pdf#page=3",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # The Legislature enacted section 290.0122 for taxable years
        # beginning after December 31, 2018. For earlier years, return
        # real estate taxes under the federal cap.
        return tax_unit("capped_property_taxes", period)

    def formula_2019(tax_unit, period, parameters):
        real_estate_taxes = add(tax_unit, period, ["real_estate_taxes"])
        # Schedule M1SA line 6 covers personal property taxes paid by the
        # filers. A dependent's payment belongs on their own return.
        personal_property_taxes = tax_unit_non_dep_sum(
            "mn_personal_property_taxes", tax_unit, period
        )
        property_taxes = real_estate_taxes + personal_property_taxes
        p = parameters(
            period
        ).gov.states.mn.tax.income.deductions.itemized.property_taxes
        filing_status = tax_unit("filing_status", period)
        return min_(max_(property_taxes, 0), p.cap[filing_status])
