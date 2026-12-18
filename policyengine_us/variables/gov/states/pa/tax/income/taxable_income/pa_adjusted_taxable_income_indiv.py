from policyengine_us.model_api import *


class pa_adjusted_taxable_income_indiv(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania income after deductions attributable to each filer"
    unit = USD
    definition_period = YEAR
    # PA-40 line 11, used to compute each spouse's tax for Schedule SP.
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21"
    defined_for = StateCode.PA

    adds = ["pa_taxable_income_indiv"]
    subtracts = ["pa_529_plan_deduction_indiv"]
