from policyengine_us.model_api import (
    USD,
    YEAR,
    Person,
    StateCode,
    Variable,
    min_,
    where,
)


class pa_529_deduction_ceiling(Variable):
    value_type = float
    entity = Person
    label = "Maximum Pennsylvania 529 deduction for each filer"
    unit = USD
    definition_period = YEAR
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.tax.income.deductions.plan_529
        bound = person("pa_529_income_bound", period)
        count = person("pa_529_beneficiary_count", period)
        on_filers = person.tax_unit("pa_529_counts_on_filers", period)
        # A count recorded on a beneficiary does not identify the
        # contributor. Only the pooled beneficiary cap applies then.
        return where(on_filers, min_(p.cap * count, bound), bound)
