from policyengine_us.model_api import *


class co_ptc_rebate_heat_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Property Tax/Rent/Heat Rebate heat or fuel expenses"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF page 3, C.R.S. 39-31-101(4)(c)
        "https://content.leg.colorado.gov/sites/default/files/documents/2024A/bills/sl/2024a_sl_475.pdf#page=3",
        # PDF pages 10-11, Lines 10 and 12
        "https://tax.colorado.gov/sites/default/files/documents/Book104PTC_2025.pdf#page=10",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.property.ptc_rebate.heat
        spm_unit = tax_unit.spm_unit
        # When heat is included in rent, a share of rent is presumed to be
        # for heat or fuel.
        heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
        rent = add(tax_unit, period, ["rent"])
        # heating_expense is the SPM unit's bill. A shared bill does not
        # identify each claimant's share, so it is assigned only when the SPM
        # unit contains one tax unit; claimants report their own share.
        # The tax-unit heating_expenses variable applies the same rule, but it
        # holds the Michigan claimant's November-October costs and falls back
        # to the deprecated heating_expense_person input when heating_type is
        # UNSPECIFIED (issue #9284). Line 10 counts heat paid in the calendar
        # year, so this reads the SPM unit's bill directly.
        heating_bill = max_(spm_unit("heating_expense", period), 0)
        tax_units_in_spm_unit = add(spm_unit, period, ["is_tax_unit_head"])
        own_bill = where(tax_units_in_spm_unit == 1, heating_bill, 0)
        return where(heat_in_rent, p.rent_rate * rent, own_bill)
