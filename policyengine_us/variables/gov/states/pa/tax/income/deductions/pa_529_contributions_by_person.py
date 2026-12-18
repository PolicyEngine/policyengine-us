from policyengine_us.model_api import *


class pa_529_contributions_by_person(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Pennsylvania 529 contributions match the individual amounts"
    definition_period = YEAR
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        contributions = tax_unit("investment_in_529_plan", period)
        individual = add(tax_unit, period, ["investment_in_529_plan_indv"])
        return contributions == individual
