from policyengine_us.model_api import *


class wv_gross_household_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "West Virginia gross household income"
    reference = (
        "https://code.wvlegislature.gov/11-21-23/",
        "https://tax.wv.gov/Documents/TaxForms/2021/it140.pdf#page=13",
        "https://tax.wv.gov/Documents/PIT/2022/PersonalIncomeTaxFormsAndInstructions.2022.pdf#page=14",
    )
    definition_period = YEAR
    defined_for = StateCode.WV

    def formula(tax_unit, period, parameters):
        sources = parameters(
            period
        ).gov.states.wv.tax.income.credits.heptc.gross_household_income.sources
        # 11-21-23(a) compares property tax with "the taxpayer's gross
        # household income", so the amounts that (d)(1) adds to federal AGI
        # are the head's and spouse's, like AGI itself.
        # Candidate: us-wv:heptc-gross-household-income-other-members
        return tax_unit_non_dep_add(tax_unit, period, sources)
