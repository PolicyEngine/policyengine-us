from policyengine_us.model_api import YEAR, StateCode, TaxUnit, Variable


class pa_529_counts_on_filers(Variable):
    value_type = bool
    entity = TaxUnit
    label = "All Pennsylvania 529 beneficiary counts are on the filers"
    definition_period = YEAR
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        count = person("pa_529_beneficiary_count", period)
        return ~tax_unit.any(~filer & (count > 0))
