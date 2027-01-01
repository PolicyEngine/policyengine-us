from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.deductions.itemizing.salt import (
    filer_real_estate_taxes,
)


class ne_itemized_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "NE itemized deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716.01",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2021/f_1040n_booklet.pdf#page=8",
        "https://revenue.nebraska.gov/sites/default/files/doc/2022_Ne_Individual_Income_Tax_Booklet_8-307-2022_final_5.pdf#page=9",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2023/incometax/f_1040n_booklet_2023_Final.pdf#page=9",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2024/f_Individual_Income_Tax_Booklet.pdf#page=10",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2025/f_Individual_Income_Tax_Booklet.pdf#page=14",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_1040n.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2024.pdf#page=3",
        # PDF pages 94-95.
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=94",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        # Neb. Rev. Stat. 77-2716.01(4): federal itemized deductions "except
        # for the amount for state or local income taxes included in federal
        # itemized deductions before any federal disallowance".
        # Form 1040N line 7: federal Schedule A line 17 (line 18 in 2026).
        federal_itemized = tax_unit("itemized_taxable_income_deductions", period)
        # Remove all income taxes the filer enters on Schedule A line 5a. A
        # reported election says which tax that is. Without one, the
        # model infers that choice from the federal return: the filer enters
        # income taxes if they exceed sales taxes, unless sales taxes give the
        # same federal SALT deduction.
        # Limitation: the model chooses on federal SALT alone. It does not
        # compare combined federal and Nebraska tax, so it removes income
        # taxes even when the sales-tax choice would cost less federal tax
        # than it saves in Nebraska tax.
        income_taxes = add(
            tax_unit, period, ["state_withheld_income_tax", "local_income_tax"]
        )
        sales_taxes = tax_unit("state_and_local_sales_tax", period)
        property_taxes = filer_real_estate_taxes(tax_unit, period) + tax_unit(
            "personal_property_tax_deduction", period
        )
        salt_if_sales = min_(tax_unit("salt_cap", period), property_taxes + sales_taxes)
        claims_income_taxes = (income_taxes > sales_taxes) & (
            tax_unit("salt_deduction", period) > salt_if_sales
        )
        line_5a = tax_unit("state_and_local_sales_or_income_tax", period)
        election = tax_unit("state_and_local_tax_election", period)
        elections = election.possible_values
        income_taxes_removed = select(
            [election == elections.INCOME_TAX, election == elections.SALES_TAX],
            [max_(line_5a, 0), 0],
            default=where(claims_income_taxes, income_taxes, 0),
        )
        # Form 1040N line 9 (line 7 minus line 8) can be negative, but line 10
        # takes the larger of it and the standard deduction, so the floor
        # changes no tax.
        return max_(0, federal_itemized - income_taxes_removed)
