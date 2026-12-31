from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_nontaxable_alimony(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania Property Tax/Rent Rebate alimony outside federal AGI"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Alimony received that federal gross income leaves out. Household "
        "income for the Pennsylvania Property Tax/Rent Rebate counts alimony "
        "(53 P.S. 6926.1303, 'Income' paragraph (1); PA-1000 line 11c). "
        "Federal adjusted gross income already holds alimony under a divorce "
        "instrument executed before 2019, so only the rest is added and "
        "alimony counts once."
    )
    reference = (
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=8",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        alimony = person("alimony_income", period)
        sources = parameters(period).gov.irs.gross_income.sources
        # Federal gross income holds taxable_alimony_income, the alimony under
        # pre-2019 divorce instruments, when that is a listed source.
        in_federal_gross_income = "taxable_alimony_income" in sources
        taxable_alimony = (
            person("taxable_alimony_income", period) * in_federal_gross_income
        )
        return max_(alimony - taxable_alimony, 0)
