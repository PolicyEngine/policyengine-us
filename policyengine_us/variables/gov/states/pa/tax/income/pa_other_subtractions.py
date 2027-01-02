from policyengine_us.model_api import *


class pa_other_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania other subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    documentation = (
        "Pennsylvania other deductions against taxable income reported on Form PA-40, "
        "Line 10 (Other deductions). An entered amount replaces the computed "
        "HSA and Pennsylvania ABLE deductions. IRC 529 contributions (code T) "
        "are computed separately."
    )
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"

    def formula_2006(tax_unit, period, parameters):
        hsa = tax_unit("health_savings_account_ald", period)
        able = tax_unit_non_dep_add(tax_unit, period, ["pa_able_deduction_person"])
        return hsa + able
