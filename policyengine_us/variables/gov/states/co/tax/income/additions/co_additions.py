from policyengine_us.model_api import *


class co_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado additions to federal taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        # C.R.S. 39-22-104 . Income tax imposed on individuals, estates, and trusts - section (3)
        "https://law.justia.com/codes/colorado/2022/title-39/article-22/part-1/section-39-22-104/",
        # 2022 Colorado Individual Income Tax Filing Guide - Additions
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=5",
        # 2021 Colorado Individual Income Tax Filing Guide - Additions
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2021.pdf#page=5",
        # Individual Income Tax Guide - Part 3 Additions to Taxable Income
        "https://tax.colorado.gov/individual-income-tax-guide",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.income.additions
        additions = add(tax_unit, period, p.additions)
        # Line 9 includes the bond interest. Core fills in 0 for line 9 when
        # only another return enters it (PolicyEngine/policyengine-core#810), so
        # count at least the bond interest.
        line_9 = tax_unit("co_other_additions", period)
        bond_interest = tax_unit("co_taxable_state_local_bond_interest", period)
        return additions + max_(0, bond_interest - line_9)
