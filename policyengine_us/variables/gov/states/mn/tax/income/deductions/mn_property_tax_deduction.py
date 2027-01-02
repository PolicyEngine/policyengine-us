from policyengine_us.model_api import *


class mn_property_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota property tax deduction"
    unit = USD
    definition_period = YEAR
    documentation = "Real estate and personal property taxes allowable for Minnesota itemized deductions."
    reference = (
        "https://www.revisor.mn.gov/statutes/2019/cite/290.993",
        # 26 U.S.C. 164(a)(1) and (2), 2016 edition
        "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleA-chap1-subchapB-partVI-sec164.htm",
        # 2018 Schedule M1SA, lines 6-8 and instructions, PDF pages 1, 3
        "https://www.revenue.state.mn.us/sites/default/files/2021-11/m1sa_18.pdf#page=1",
        "https://www.revisor.mn.gov/statutes/cite/290.0122#stat.290.0122.3",
        # Laws 2019, First Special Session, chapter 6, article 1, section 16
        "https://www.revisor.mn.gov/laws/2019/1/Session+Law/Chapter/6/",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        # Through 2018 Minnesota allowed both taxes as 26 U.S.C. 164(a) did
        # in 2016, without a limit: section 290.993 kept that treatment for
        # 2018, when Schedule M1SA adds lines 6 and 7.
        real_estate_taxes = add(tax_unit, period, ["real_estate_taxes"])
        personal_property_taxes = tax_unit_non_dep_sum(
            "mn_personal_property_taxes", tax_unit, period
        )
        # A refund reduces line 6 (real estate taxes) alone, not below zero.
        return max_(real_estate_taxes, 0) + personal_property_taxes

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
        # A net amount below zero, as when refunds exceed the taxes paid,
        # gives no deduction rather than reducing other itemized deductions.
        return min_(max_(property_taxes, 0), p.cap[filing_status])
