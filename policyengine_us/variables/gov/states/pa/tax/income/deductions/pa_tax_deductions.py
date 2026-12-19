from policyengine_us.model_api import *


class pa_tax_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "PA deductions against taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2021/2021_pa-40in.pdf#page=20",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        deductions = add(
            tax_unit, period, ["pa_529_plan_deduction", "pa_other_subtractions"]
        )
        total_taxable_income = tax_unit("pa_total_taxable_income", period)
        if not deductions.any():
            return deductions
        separate = tax_unit("pa_separate_incomes_available", period)
        if not separate.any():
            return min_(deductions, total_taxable_income)
        # Limit each spouse's identifiable 529 deduction to their own line 9.
        # Other subtractions and return-level 529 amounts stay pooled.
        person = tax_unit.members
        filer = ~person("is_tax_unit_dependent", period)
        payments = person("pa_529_plan_deduction_person", period)
        income = person("pa_separate_taxable_income", period)
        excess = tax_unit.sum(max_(0, payments - income) * filer)
        allowed = deductions - where(separate, excess, 0)
        return min_(allowed, total_taxable_income)
