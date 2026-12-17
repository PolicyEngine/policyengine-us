from policyengine_us.model_api import *

# PA law does not allow standard deductions, deductions for personal exemptions, itemized deductions or deductions for personal expenses.
# However, PA does allow deductions for 529 plan contributions.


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
        # Each spouse's deduction cannot exceed the income that spouse would
        # report on a separate return. Income recorded only for the tax unit
        # could be either spouse's, so it does not limit either of them.
        person = tax_unit.members
        own_income = person("pa_taxable_income_filed_separately", period)
        unassigned_income = tax_unit("pa_other_additions", period)
        plan_529 = tax_unit.sum(
            min_(
                person("pa_529_plan_deduction_person", period),
                own_income + tax_unit.project(unassigned_income),
            )
        )
        # The other subtractions are recorded only for the tax unit, so their
        # separate limits are not modeled.
        deductions = plan_529 + tax_unit("pa_other_subtractions", period)
        # PA-40 line 10 cannot exceed line 9, total PA taxable income.
        total_taxable_income = tax_unit("pa_total_taxable_income", period)
        return min_(deductions, total_taxable_income)
