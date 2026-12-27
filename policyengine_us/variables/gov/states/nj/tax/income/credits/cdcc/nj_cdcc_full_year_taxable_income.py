from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.tax.income.adjusted_gross_income.nj_agi import (
    nj_agi_from_income,
)


class nj_cdcc_full_year_taxable_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Full-year taxable income for New Jersey dependent care credit eligibility"
    documentation = (
        "Supply full-year New Jersey taxable income when filing a part-year "
        "return. The default estimates it from annual income, modeled "
        "deductions and exemptions, with resident-return taxable income as "
        "a fallback when annual income inputs are incomplete."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2022/1040i.pdf#page=44",
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=46",
    )

    def formula(tax_unit, period, parameters):
        annual_agi = nj_agi_from_income(tax_unit, period, parameters)
        deductions = tax_unit("nj_total_deductions", period)
        exemptions = tax_unit("nj_total_exemptions", period)
        property_tax_deduction = tax_unit("nj_property_tax_deduction", period)
        estimated_income = annual_agi - deductions - exemptions - property_tax_deduction
        return max_(tax_unit("nj_taxable_income", period), estimated_income)
