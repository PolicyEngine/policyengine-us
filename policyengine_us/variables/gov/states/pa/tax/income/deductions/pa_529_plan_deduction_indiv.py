from policyengine_us.model_api import (
    USD,
    YEAR,
    Person,
    StateCode,
    Variable,
    min_,
    where,
)


class pa_529_plan_deduction_indiv(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania 529 plan deduction attributable to each filer"
    unit = USD
    definition_period = YEAR
    # PA-40 IN, pages 20-21: the beneficiary and income limits apply
    # separately to each spouse.
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20"
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        contributions = person("investment_in_529_plan_indv", period)
        ceiling = person("pa_529_deduction_ceiling", period)
        by_person = person.tax_unit("pa_529_contributions_by_person", period)
        return where(by_person, min_(contributions, ceiling), 0)
