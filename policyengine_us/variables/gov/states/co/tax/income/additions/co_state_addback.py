from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)
from policyengine_us.tools.schedule_a_line_5a import line_5a_state_income_tax


class co_state_addback(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado state income tax addback"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.colorado.gov/income-tax-topics-state-income-tax-addback",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2021.pdf#page=5",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=5",
        # C.R.S. 39-22-104(3)(d)(I): add back "the deduction claimed" for state
        # income taxes. Colorado Revised Statutes 2024, title 39, PDF page 387.
        "https://content.leg.colorado.gov/sites/default/files/images/olls/crs2024-title-39.pdf#page=387",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        federal_itemizer = tax_unit("tax_unit_itemizes", period)
        # State income tax claimed on federal Schedule A line 5a: zero when
        # line 5a holds sales tax (reported, or matching the sales tax and not
        # the income tax), and the supplied line 5a amount when there is one.
        state_inctax = line_5a_state_income_tax(tax_unit, period)
        property_taxes = filer_real_estate_taxes(tax_unit, period) + tax_unit(
            "personal_property_tax_deduction", period
        )
        # When SALT is capped, Colorado worksheet line a is Schedule A line 5e
        # minus property taxes, floored at zero.
        irs_schA_line_5d = state_inctax + property_taxes
        irs_schA_line_5e = tax_unit("salt_deduction", period)
        ws_line_a = where(
            irs_schA_line_5d > irs_schA_line_5e,
            max_(0, irs_schA_line_5e - property_taxes),
            state_inctax,
        )
        p = parameters(period).gov.irs.deductions
        ws_line_b = add(tax_unit, period, p.itemized_deductions)
        ws_line_c = tax_unit("standard_deduction", period)
        ws_line_d = max_(0, ws_line_b - ws_line_c)
        return federal_itemizer * min_(ws_line_a, ws_line_d)
